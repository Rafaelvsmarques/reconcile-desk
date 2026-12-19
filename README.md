# Reconcile Desk

**Reconciliação determinística de registros | Deterministic transaction reconciliation**

MVP de portfólio desenvolvido com apoio de IA. Apenas dados fictícios ou autorizados. Não é aconselhamento financeiro, sistema contábil, ferramenta de auditoria certificada ou autorização de pagamento.

## Português

O Reconcile Desk compara dois arquivos CSV de registros de transações, valida datas, moedas, valores e identificadores, procura correspondências **exatas** e gera uma fila de divergências para inspeção humana.

- Identifica correspondências por ID único, data ISO, moeda e valor decimal iguais.
- Mantém como exceções IDs duplicados/ambíguos, valores/datas/moedas diferentes e registros faltantes de um lado.
- Usa `Decimal` para comparar centavos sem operações de ponto flutuante binário; BRL, USD e EUR são moedas separadas, sem conversão.
- Registra uma revisão manual sem alterar o resultado da comparação; nenhuma aproximação, fuzzy matching ou autoaprovação.
- Exporta um CSV detalhado, JSON agregado e modelo de revisão. Os arquivos de origem não são modificados.

### Executar

Python 3.11+; nenhuma dependência externa obrigatória. Execute na raiz:

```bash
python -m reconcile_desk examples/left.csv examples/right.csv --output report.csv --summary summary.json --review-template review.csv
```

A amostra sintética contém 8 IDs: 2 correspondências exatas, 3 divergências, 1 ambiguidade e 2 ausências (uma em cada lado). Abra o CSV e inspecione as linhas de origem informadas. Para revisar, altere decisões/notas no modelo e reexecute com novos destinos:

```bash
python -m reconcile_desk examples/left.csv examples/right.csv --reviews examples/reviews.csv --output reviewed.csv --summary reviewed-summary.json
```

O comando aceita `pending`, `investigate` e `acknowledged`. Os dois últimos exigem nota. Um registro reconhecido continua sendo uma exceção, não uma aprovação ou resolução financeira. As saídas não sobrescrevem arquivos existentes. Sem `--output`, o CSV é impresso no terminal.

## English

Reconcile Desk is a local CLI prototype that compares two synthetic transaction datasets. It uses exact identifiers, dates, currencies and Decimal amounts, reports unmatched, mismatched or duplicate IDs and provides an exception review template. Manual review notes do not change comparison status or approve transactions.

Run with Python 3.11+:

```bash
python -m reconcile_desk examples/left.csv examples/right.csv --output report.csv --summary summary.json --review-template review.csv
python -m reconcile_desk examples/left.csv examples/right.csv --reviews examples/reviews.csv --output reviewed.csv
python -m unittest discover -s tests -v
```

No paid API, external service, real transaction, currency conversion, fuzzy matching or generated approval is required.

### CSV contract and result semantics

UTF-8 (optional BOM), comma-separated, exact header and order:

```csv
transaction_id,date,currency,amount,description
SYN-001,2026-12-18,BRL,100.00,Synthetic example
```

ID: alphanumeric start, 1–64 ASCII letters/digits/dots/underscores/hyphens, case-sensitive. Date must be YYYY-MM-DD. Supported currencies BRL/USD/EUR. Amount: signed decimal up to 12 integer and 2 fractional digits, dot separator; no rounding conflict or scientific notation. Description: optional plain text, up to 300 characters. File limit 2 MiB and 10,000 rows. Invalid inputs are rejected as a whole with a line-specific error.

| Status | Meaning |
|---|---|
| matched | Exactly one record on each side and equal date, currency, amount |
| mismatch | One each but at least one compared field differs |
| ambiguous | Duplicate ID on either side, regardless of apparent matches |
| missing_left | Only right contains an ID |
| missing_right | Only left contains an ID |

Description is informative, not a matching key. Duplicate rows include counts and source line numbers; no arbitrary candidate is chosen. Review template fields: transaction_id,decision,note. An acknowledged or investigated item is still counted as an exception. Negative amounts are valid signed numbers, not automatically interpreted as refunds or liabilities.

### Architecture

```mermaid
flowchart LR
    A[Left CSV] --> V[Schema / value validation]
    B[Right CSV] --> V
    V --> G[Group by exact ID]
    G --> M[Unique-pair comparison]
    M --> Q[Exception queue]
    M --> R[CSV / JSON report]
    Q --> H[Manual notes]
    H --> R
```

Core implementation in `reconcile_desk/core.py`; CLI in `reconcile_desk/__main__.py`. See [security and limits](SECURITY.md), [AI disclosure](AI_USAGE.md), [test record](TEST_RESULTS.md), [interview guide](INTERVIEW_GUIDE.md) and [business hypothesis](docs/BUSINESS_CASE.md).

### Limitations and roadmap

- No banking integrations, authentication, real transaction data, currency exchange, accounting judgement, transaction approval, audit attestation or regulatory compliance.
- Exactly matched means comparison keys agree; it does not prove actual payment, legal validity or ledger completeness.
- Local CSV only. Review notes are external files, not authenticated, immutable or bound to source file hashes. Reconcile again after source changes and reconsider decisions.
- Future: source hash/version binding, separate authenticated reviewers, immutable review history, configurable business rules with validation, larger datasets and reproducible synthetic benchmarks.
- CI configuration supplied; remote execution not verified. License: MIT.
