from __future__ import annotations

import csv
import io
import json
import re
import stat
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 10_000
TX_HEADER = ("transaction_id", "date", "currency", "amount", "description")
REVIEW_HEADER = ("transaction_id", "decision", "note")
SUPPORTED_CURRENCIES = ("BRL", "USD", "EUR")
REVIEW_DECISIONS = ("pending", "investigate", "acknowledged")
REPORT_HEADER = ("transaction_id", "status", "reasons", "left_count", "right_count",
                 "left_lines", "right_lines", "left_date", "right_date", "left_currency",
                 "right_currency", "left_amount", "right_amount", "left_description",
                 "right_description", "review_decision", "review_note")


class ReconcileError(ValueError):
    """Malformed input or invalid review decision."""


@dataclass(frozen=True)
class Transaction:
    transaction_id: str
    day: date
    currency: str
    amount: Decimal
    description: str
    line: int


def read_local_csv(path: str | Path, header: tuple[str, ...]) -> list[tuple[int, dict]]:
    if "://" in str(path) or str(path).startswith(("//", "\\\\")):
        raise ReconcileError("Input must be a local CSV path.")
    local = Path(path)
    try:
        if local.is_symlink() or not stat.S_ISREG(local.stat().st_mode):
            raise ReconcileError("Input must be a regular local file, not a symbolic link.")
        if local.stat().st_size > MAX_BYTES:
            raise ReconcileError("CSV exceeds 2 MiB size limit.")
        with local.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ReconcileError("CSV exceeds 2 MiB size limit.")
        decoded = raw.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise ReconcileError("Use a readable UTF-8 CSV file.") from exc
    if "\x00" in decoded:
        raise ReconcileError("CSV contains NUL characters.")
    try:
        reader = csv.DictReader(io.StringIO(decoded, newline=""), strict=True)
        if tuple(reader.fieldnames or ()) != header:
            raise ReconcileError("Expected CSV header: " + ",".join(header))
        rows = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ReconcileError(f"Line {reader.line_num}: incorrect column count.")
            rows.append((reader.line_num, row))
            if len(rows) > MAX_ROWS:
                raise ReconcileError("CSV exceeds 10,000 data rows.")
        return rows
    except csv.Error as exc:
        raise ReconcileError("Invalid CSV structure.") from exc


def valid_id(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value):
        raise ReconcileError("Transaction ID must be 1–64 ASCII letters, digits, dots, underscores or hyphens; begin alphanumeric.")
    return value


def valid_date(value: str) -> date:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ReconcileError("Date must be YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ReconcileError("Date is invalid.") from exc


def valid_amount(value: str) -> Decimal:
    if not re.fullmatch(r"-?[0-9]{1,12}(?:\.[0-9]{1,2})?", value):
        raise ReconcileError("Amount must be a decimal string with up to 12 integer and 2 fractional digits; use a dot.")
    try:
        amount = Decimal(value).quantize(Decimal("0.01"))
        return Decimal("0.00") if amount == 0 else amount
    except InvalidOperation as exc:
        raise ReconcileError("Invalid decimal amount.") from exc


def valid_text(value: str, maximum: int) -> str:
    if len(value) > maximum or any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ReconcileError(f"Text must contain at most {maximum} characters and no control characters.")
    return value


def load_transactions(path: str | Path) -> list[Transaction]:
    result = []
    for line, row in read_local_csv(path, TX_HEADER):
        try:
            if row["currency"] not in SUPPORTED_CURRENCIES:
                raise ReconcileError("Currency must be BRL, USD or EUR; no conversion is performed.")
            result.append(Transaction(valid_id(row["transaction_id"]), valid_date(row["date"]),
                          row["currency"], valid_amount(row["amount"]),
                          valid_text(row["description"], 300), line))
        except ReconcileError as exc:
            raise ReconcileError(f"Line {line}: {exc}") from exc
    return result


def load_reviews(path: str | Path) -> dict:
    result = {}
    for line, row in read_local_csv(path, REVIEW_HEADER):
        try:
            key = valid_id(row["transaction_id"])
            decision = row["decision"]
            note = valid_text(row["note"], 500)
            if decision not in REVIEW_DECISIONS:
                raise ReconcileError("Review decision must be pending, investigate or acknowledged.")
            if decision != "pending" and not note.strip():
                raise ReconcileError("A review note is required for investigate or acknowledged.")
            if key in result:
                raise ReconcileError("Duplicate review ID.")
            result[key] = (decision, note)
        except ReconcileError as exc:
            raise ReconcileError(f"Review line {line}: {exc}") from exc
    return result


def group(rows: list[Transaction]) -> dict[str, list[Transaction]]:
    grouped = defaultdict(list)
    for row in rows:
        grouped[row.transaction_id].append(row)
    return grouped


def side_fields(rows: list[Transaction], side: str) -> dict:
    sample = rows[0] if len(rows) == 1 else None
    return {
        f"{side}_count": len(rows),
        f"{side}_lines": ";".join(str(row.line) for row in rows),
        f"{side}_date": sample.day.isoformat() if sample else "",
        f"{side}_currency": sample.currency if sample else "",
        f"{side}_amount": format(sample.amount, ".2f") if sample else "",
        f"{side}_description": sample.description if sample else "",
    }


def reconcile(left: list[Transaction], right: list[Transaction], reviews: dict | None = None) -> list[dict]:
    a, b = group(left), group(right)
    reviews = reviews or {}
    results = []
    exception_ids = set()
    for key in sorted(a.keys() | b.keys()):
        first, second = a.get(key, []), b.get(key, [])
        reasons = []
        if len(first) > 1 or len(second) > 1:
            status = "ambiguous"
            if len(first) > 1:
                reasons.append("duplicate_left")
            if len(second) > 1:
                reasons.append("duplicate_right")
            if not first:
                reasons.append("missing_left")
            if not second:
                reasons.append("missing_right")
        elif not first:
            status, reasons = "missing_left", ["missing_left"]
        elif not second:
            status, reasons = "missing_right", ["missing_right"]
        else:
            f, s = first[0], second[0]
            if f.day != s.day:
                reasons.append("date_differs")
            if f.currency != s.currency:
                reasons.append("currency_differs")
            if f.amount != s.amount:
                reasons.append("amount_differs")
            status = "mismatch" if reasons else "matched"
        if status != "matched":
            exception_ids.add(key)
        decision, note = reviews.get(key, ("pending", "")) if status != "matched" else ("not_required", "")
        results.append({
            "transaction_id": key, "status": status, "reasons": ";".join(reasons),
            **side_fields(first, "left"), **side_fields(second, "right"),
            "review_decision": decision, "review_note": note,
        })
    if set(reviews) - exception_ids:
        raise ReconcileError("Review contains an unknown or exactly matched transaction ID.")
    return results


def csv_safe(value) -> str:
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\n", "\r")) else text


def report_csv(rows: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=REPORT_HEADER)
    writer.writeheader()
    for row in rows:
        # Os valores monetários são strings decimais padronizadas, geradas apenas após validação com Decimal.
        writer.writerow({key: row[key] if key in ("left_amount", "right_amount") else csv_safe(row[key]) for key in REPORT_HEADER})
    return output.getvalue()


def reviews_csv(rows: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(REVIEW_HEADER)
    for row in rows:
        if row["status"] != "matched":
            writer.writerow((row["transaction_id"], row["review_decision"], csv_safe(row["review_note"])))
    return output.getvalue()


def summarize(rows: list[dict]) -> dict:
    counts = Counter(row["status"] for row in rows)
    decisions = Counter(row["review_decision"] for row in rows if row["status"] != "matched")
    reasons = Counter(reason for row in rows for reason in row["reasons"].split(";") if reason)
    return {
        "unique_transaction_ids": len(rows),
        "left_records": sum(row["left_count"] for row in rows),
        "right_records": sum(row["right_count"] for row in rows),
        "status_counts": {key: counts[key] for key in ("matched", "mismatch", "ambiguous", "missing_left", "missing_right")},
        "exception_ids": len(rows) - counts["matched"],
        "review_counts": {key: decisions[key] for key in REVIEW_DECISIONS},
        "reason_counts": dict(sorted(reasons.items())),
        "interpretation": "Exact match compares ID, ISO date, currency and decimal amount only. Review notes do not change reconciliation status."
    }


def save_outputs(outputs: list[tuple[str, str, str]]) -> None:
    """Check named destinations before writing, then exclusively create each."""
    seen = set()
    for filename, _, suffix in outputs:
        path = Path(filename)
        if path.suffix.lower() != suffix:
            raise ReconcileError(f"Output requires extension {suffix}.")
        normalized = path.resolve()
        if normalized in seen or path.exists() or path.is_symlink():
            raise ReconcileError("Output already exists or duplicates another destination; no overwrites allowed.")
        if not path.parent.is_dir():
            raise ReconcileError("Output directory does not exist.")
        seen.add(normalized)
    try:
        for filename, content, _ in outputs:
            with Path(filename).open("x", encoding="utf-8", newline="") as file:
                file.write(content)
    except OSError as exc:
        raise ReconcileError("Output creation failed; check if an earlier report was created.") from exc
