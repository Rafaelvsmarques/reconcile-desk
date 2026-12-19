# Study and interview guide

Relevant roles: junior data analyst, integration analyst, automation developer, technical support, operations tooling.

## Technical questions

- Why use Decimal rather than float for money-like fields? Decimal exactly preserves allowed cent values; floats can introduce tiny binary representation errors.
- Why exact transaction ID? No unverified inference: similarity can yield false correspondence. Duplicates remain ambiguous even if one candidate shares the same amount.
- Why compare currency and date separately? A raw number across currencies has no comparable value without an explicit conversion rule. Date mismatches may reflect timing or error but must not be silently ignored.
- What is a matched status? Equality of four configured fields with unique IDs in both datasets. It is not evidence of settlement or financial validity.
- Why don't review notes alter matches? An annotation is distinct from a system outcome; this version does not have authorization or evidence integration to resolve exceptions.
- Why export source line numbers and counts? They help locate raw records for manual inspection without selecting a duplicate arbitrarily.
- What security concern exists in CSV exports? Some spreadsheet applications interpret leading symbols as formulas; protect untrusted text but keep validated numeric amount columns numeric-looking.

## Practical exercises (do independently)

1. Reconcile the provided examples and explain each of the eight IDs.
2. Add duplicate IDs to both datasets and prove no exact match is assigned.
3. Create a synthetic record with valid negative amount and compare Decimal normalization.
4. Modify a currency; explain why auto-conversion is not implemented.
5. Add a manual note, regenerate the report, and verify that the exception count is unchanged.
6. Propose source-hash versioning for review records and write a test proving stale review rejection.
7. Add synthetic data-volume tests while reporting actual timing and hardware, not a fabricated benchmark.

## Truthful portfolio phrase after reproducing and reviewing

PT: Protótipo de conciliação de registros assistido por IA, usando Python e Decimal, com correspondência exata, validação CSV, fila de divergências e relatórios de revisão manual.

EN: AI-assisted record reconciliation prototype using Python and Decimal, with exact matching, CSV validation, exception reporting and manual review annotations.
