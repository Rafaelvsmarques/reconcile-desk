import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from reconcile_desk.core import (
    ReconcileError, load_transactions, load_reviews, valid_date, valid_amount, valid_id,
    reconcile, report_csv, reviews_csv, summarize, save_outputs, MAX_BYTES
)

EXAMPLES = Path(__file__).parents[1] / "examples"
HEADER = "transaction_id,date,currency,amount,description\n"

class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.left = load_transactions(EXAMPLES / "left.csv")
        self.right = load_transactions(EXAMPLES / "right.csv")

    def file(self, name, content):
        path = self.root / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_expected_synthetic_statuses(self):
        rows = reconcile(self.left, self.right)
        data = {r["transaction_id"]:r for r in rows}
        self.assertEqual([r["transaction_id"] for r in rows], sorted(data))
        self.assertEqual(data["SYN-001"]["status"], "matched")
        self.assertEqual(data["SYN-002"]["reasons"], "amount_differs")
        self.assertEqual(data["SYN-003"]["status"], "missing_right")
        self.assertEqual(data["SYN-004"]["status"], "ambiguous")
        self.assertEqual(data["SYN-004"]["left_count"], 2)
        self.assertEqual(data["SYN-004"]["left_lines"], "5;6")
        self.assertEqual(data["SYN-005"]["status"], "missing_left")
        self.assertEqual(data["SYN-006"]["status"], "matched")
        self.assertEqual(data["SYN-007"]["reasons"], "date_differs")
        self.assertEqual(data["SYN-008"]["reasons"], "currency_differs")

    def test_summary_counts(self):
        summary = summarize(reconcile(self.left, self.right))
        self.assertEqual(summary["unique_transaction_ids"], 8)
        self.assertEqual(summary["left_records"], 8)
        self.assertEqual(summary["right_records"], 7)
        self.assertEqual(summary["status_counts"], {"matched":2,"mismatch":3,"ambiguous":1,"missing_left":1,"missing_right":1})
        self.assertEqual(summary["exception_ids"], 6)
        self.assertEqual(summary["review_counts"]["pending"], 6)

    def test_duplicate_both_sides_never_auto_matches(self):
        rows = reconcile([self.left[0], self.left[0]], [self.right[0], self.right[0]])
        self.assertEqual(rows[0]["status"], "ambiguous")
        self.assertEqual(rows[0]["reasons"], "duplicate_left;duplicate_right")

    def test_review_does_not_change_reconciliation(self):
        rows = reconcile(self.left, self.right, load_reviews(EXAMPLES / "reviews.csv"))
        data = {r["transaction_id"]:r for r in rows}
        self.assertEqual(data["SYN-004"]["review_decision"], "acknowledged")
        self.assertEqual(data["SYN-004"]["status"], "ambiguous")
        self.assertEqual(data["SYN-002"]["review_decision"], "investigate")
        self.assertEqual(summarize(rows)["exception_ids"], 6)
        self.assertEqual(summarize(rows)["review_counts"]["pending"], 4)
        parsed = list(csv.DictReader(io.StringIO(reviews_csv(rows))))
        self.assertEqual(len(parsed), 6)

    def test_strict_validation_of_amount_date_id(self):
        self.assertEqual(valid_amount("-1.5"), Decimal("-1.50"))
        self.assertEqual(valid_amount("0.10"), Decimal("0.10"))
        self.assertEqual(valid_amount("-0.00"), Decimal("0.00"))
        for value in ("NaN","1e2","1,00","5.555","+2"," 2","1234567890123"):
            with self.subTest(value=value), self.assertRaises(ReconcileError):
                valid_amount(value)
        for value in ("2024-02-30","18/12/2026","20261218"):
            with self.assertRaises(ReconcileError):
                valid_date(value)
        for value in ("","=1"," id","á","a"*65):
            with self.assertRaises(ReconcileError):
                valid_id(value)

    def test_malformed_csv(self):
        examples = [
            "wrong,header\n",
            HEADER+"ID,2026-12-18,BRL,1\n",
            HEADER+"ID,2026-12-18,BRL,1,a,extra\n",
            HEADER+"ID,2026-12-18,JPY,1,X\n",
            HEADER+'ID,2026-12-18,BRL,1,"unterminated\n'
        ]
        for content in examples:
            with self.subTest(content=content), self.assertRaises(ReconcileError):
                load_transactions(self.file("bad.csv", content))

    def test_duplicate_and_invalid_reviews(self):
        header = "transaction_id,decision,note\n"
        for content in (
            "SYN-002,acknowledged,\n",
            "SYN-002,approved,a\n",
            "SYN-002,pending,\nSYN-002,pending,\n",
            ):
            with self.assertRaises(ReconcileError):
                load_reviews(self.file("review.csv", header+content))
        for key in ("unknown", "SYN-001"):
            with self.assertRaises(ReconcileError):
                reconcile(self.left,self.right,{key:("pending","")})

    def test_formula_mitigation_and_numeric_negative(self):
        path = self.file("formula.csv", HEADER+"ID,2026-12-18,BRL,-5.00,=1+1\n")
        rows = reconcile(load_transactions(path), [], {"ID":("investigate","@SUM(A1)")})
        row = list(csv.DictReader(io.StringIO(report_csv(rows))))[0]
        self.assertEqual(row["left_description"], "'=1+1")
        self.assertEqual(row["review_note"], "'@SUM(A1)")
        self.assertEqual(row["left_amount"], "-5.00")

    def test_no_case_folding_or_fuzzy_matching(self):
        path = self.file("cases.csv", HEADER+"syn-001,2026-12-18,BRL,100,X\n")
        rows = reconcile([self.left[0]],load_transactions(path))
        self.assertEqual([r["status"] for r in rows],["missing_right","missing_left"])

    def test_output_not_overwritten(self):
        path = self.root/"result.csv"
        save_outputs([(str(path),"first",".csv")])
        with self.assertRaises(ReconcileError):
            save_outputs([(str(path),"second",".csv")])
        self.assertEqual(path.read_text(),"first")

    def test_size_bound(self):
        path=self.root/"large.csv"
        with path.open("wb") as file:
            file.truncate(MAX_BYTES+1)
        with self.assertRaises(ReconcileError):
            load_transactions(path)

    def test_cli_end_to_end(self):
        output, summary, reviews = (self.root/name for name in ("report.csv","summary.json","review.csv"))
        cmd = [sys.executable,"-m","reconcile_desk",str(EXAMPLES/"left.csv"),str(EXAMPLES/"right.csv"),
               "--reviews",str(EXAMPLES/"reviews.csv"),"--output",str(output),"--summary",str(summary),
               "--review-template",str(reviews)]
        run = subprocess.run(cmd,capture_output=True,text=True,timeout=5)
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertEqual(json.loads(summary.read_text())["status_counts"]["matched"],2)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(output.read_text())))),8)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(reviews.read_text())))),6)
        rerun = subprocess.run(cmd,capture_output=True,text=True,timeout=5)
        self.assertEqual(rerun.returncode,2)

if __name__ == "__main__":
    unittest.main()
