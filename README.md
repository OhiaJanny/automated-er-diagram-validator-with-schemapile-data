# Automated ER Diagram Validator

Automated detection of non-trivial integrity and relationship errors in **Information Engineering / Crow's-Foot ER designs**, comparing deterministic rule-based validation, formal constraint solving, and LLM-based validation on a benchmark derived from real-world relational schemas.

## Project Overview

This repository contains the CSCE 811 Data Modeling final project:

**Automated Detection of Non-Trivial Integrity and Relationship Errors in ER Diagrams: A Comparison of Rule-Based, Constraint-Solver, and LLM-Based Validation**

The project follows the **Defense Line - Automated Logical Diagram Validation** theme. Given a normalized ER design and its relationship requirements, each validator determines whether the design is logically valid and, when invalid, identifies the corresponding logical design error(s).

Three methods are evaluated:

1. **Deterministic Rule-Based Validator**
2. **Constraint-Solver Validator using Z3**
3. **LLM-Based Validator**

All three methods use the same benchmark, normalized input representation, seven-class error taxonomy, prediction schema, held-out test set, leakage controls, and centralized evaluation pipeline.

## Real-World Data Source

The benchmark is derived from **SchemaPile-Perm v0.2**, the permissively licensed subset of SchemaPile.

SchemaPile paper:

> Till Dohmen, Radu Geacu, Madelon Hulsebos, and Sebastian Schelter. 2024. **SchemaPile: A Large Collection of Relational Database Schemas.** *Proceedings of the ACM on Management of Data*, 2(3), Article 172. https://doi.org/10.1145/3654975

Dataset:

- Project: https://schemapile.github.io/
- Zenodo: https://doi.org/10.5281/zenodo.12682521
- SchemaPile-Perm schemas: **22,989**
- SchemaPile-Perm tables: approximately **199K**

This project uses SchemaPile-Perm as a real-world data source. It does **not** replicate the original SchemaPile experiments.

## Benchmark Construction

```text
SchemaPile-Perm
    ->
download
    ->
conservative filtering
    ->
normalize into ERCase
    ->
eligibility audit for E01-E07
    ->
controlled single-error mutation
    ->
repository-grouped split
    ->
final benchmark
```

Production import:

```text
Raw schemas screened:       22,989
Accepted reference cases:    7,366
Distinct repositories:       5,897
Rejected schemas:           15,623
```

A reference case means that a schema is representable and internally consistent under this project's selected constraints. It is not a claim that every accepted real-world schema is universally optimal.

## Final Benchmark

```text
1,400 total cases
700 valid reference cases
700 controlled single-error invalid cases
7 error classes
100 invalid cases per error class
```

| Split | Valid | Invalid | Total |
|---|---:|---:|---:|
| Train | 490 | 490 | 980 |
| Dev | 105 | 105 | 210 |
| Test | 105 | 105 | 210 |
| **Total** | **700** | **700** | **1,400** |

Each error class contributes 70 train, 15 development, and 15 test invalid cases.

The primary benchmark uses **single-error invalid cases** so that per-error detection can be measured cleanly. Multi-error stress testing is reserved for future work.

## Repository-Grouped Split

A deterministic **70/15/15 repository-grouped split** is used.

All schemas from the same GitHub repository remain in one split. The same SchemaPile source schema is never reused across final benchmark cases.

This reduces source-level leakage and makes the held-out test split independent at the repository level.

## Error Taxonomy

The benchmark evaluates seven non-trivial logical ER-design errors:

1. `FK_TARGET_NOT_KEY`
2. `FK_WRONG_ENTITY`
3. `COMPOSITE_FK_INCOMPLETE`
4. `CARDINALITY_UNIQUENESS_CONFLICT`
5. `PARTICIPATION_OPTIONALITY_CONFLICT`
6. `IDENTIFYING_RELATIONSHIP_KEY_ERROR`
7. `MISSING_REQUIRED_RELATIONSHIP`

Full definitions are provided in:

```text
docs/error_taxonomy.md
```

## Eligibility Audit

Before benchmark construction, every accepted reference schema is checked for which controlled mutations can be applied generically.

| Error Type | Eligible Reference Cases |
|---|---:|
| `FK_TARGET_NOT_KEY` | 4,476 |
| `FK_WRONG_ENTITY` | 5,681 |
| `COMPOSITE_FK_INCOMPLETE` | 394 |
| `CARDINALITY_UNIQUENESS_CONFLICT` | 966 |
| `PARTICIPATION_OPTIONALITY_CONFLICT` | 7,282 |
| `IDENTIFYING_RELATIONSHIP_KEY_ERROR` | 2,164 |
| `MISSING_REQUIRED_RELATIONSHIP` | 7,366 |

Generated report:

```text
data/audits/eligibility_report.json
```

## Why Controlled Mutations?

SchemaPile provides real-world relational schemas but does not label them with this project's seven ER error classes.

To obtain exact evaluation ground truth, the project:

1. starts from an eligible reference-consistent real-world schema;
2. applies one controlled structural mutation;
3. records the intended violation and affected component; and
4. evaluates all validators against that same labeled case.

The underlying structures therefore remain real-world-derived, while the controlled mutation provides an exact evaluation target.

## Repository Structure

```text
automated-er-diagram-validator-schemapile/
|
|-- README.md
|-- requirements.txt
|-- .gitignore
|-- .env.example
|-- config.yaml
|-- pytest.ini
|
|-- docs/
|   |-- project_scope.md
|   |-- data_format.md
|   |-- error_taxonomy.md
|   `-- method_interface.md
|
|-- schemas/
|   |-- er_case.schema.json
|   `-- prediction.schema.json
|
|-- data/
|   |-- raw/
|   |-- processed/
|   |-- audits/
|   |   |-- import_report.json
|   |   `-- eligibility_report.json
|   |-- toy/
|   |   |-- valid_example.json
|   |   `-- invalid_example.json
|   |-- train.jsonl
|   |-- dev.jsonl
|   |-- test.jsonl
|   `-- dataset_manifest.json
|
|-- src/
|   |-- core/
|   |   |-- models.py
|   |   |-- io.py
|   |   |-- validator_interface.py
|   |   `-- constants.py
|   |-- data/
|   |   |-- download_schemapile.py
|   |   |-- import_schemapile.py
|   |   |-- eligibility_report.py
|   |   |-- inject_errors.py
|   |   |-- build_dataset.py
|   |   `-- render_plantuml.py
|   |-- methods/
|   |   |-- rule_based/
|   |   |   `-- validator.py
|   |   |-- constraint_solver/
|   |   |   `-- validator.py
|   |   `-- llm_based/
|   |       |-- validator.py
|   |       `-- prompt.txt
|   `-- evaluation/
|       |-- metrics.py
|       |-- evaluate.py
|       `-- compare_methods.py
|
|-- tests/
|-- outputs/
|   |-- rule_based/
|   |-- constraint_solver/
|   `-- llm_based/
|
|-- results/
|   `-- figures/
|
`-- report/
    `-- notes/
```

## Installation

Install the project dependencies from the repository root:

```powershell
python -m pip install -r requirements.txt
```

Main dependencies include `jsonschema`, `pytest`, `networkx`, `z3-solver`, `openai`, `numpy`, `pandas`, `scikit-learn`, `matplotlib`, `PyYAML`, and `python-dotenv`.

## Reproduce the Data Pipeline

### 1. Download SchemaPile-Perm

```powershell
python -m src.data.download_schemapile
```

The script downloads the published `schemapile-perm.json.gz` release and verifies its MD5 checksum.

### 2. Import and Normalize

```powershell
python -m src.data.import_schemapile
```

Outputs include:

```text
data/processed/reference_cases.jsonl
data/audits/import_report.json
```

### 3. Run the Eligibility Audit

```powershell
python -m src.data.eligibility_report
```

Output:

```text
data/audits/eligibility_report.json
```

### 4. Build the Benchmark

```powershell
python -m src.data.build_dataset --per-error auto
```

Production result:

```text
Selected 100 cases per error type.
Train: 980
Dev:   210
Test:  210
Total: 1,400
```

## Run the Validators

All validators consume the same JSON/JSONL case representation and produce predictions in the shared prediction schema.

### Rule-Based Validator

```powershell
python -m src.methods.rule_based.validator --input data/test.jsonl --output outputs/rule_based/predictions.jsonl
```

Method name:

```text
rule_based
```

### Constraint-Solver Validator

```powershell
python -m src.methods.constraint_solver.validator --input data/test.jsonl --output outputs/constraint_solver/predictions.jsonl
```

Method name:

```text
constraint_solver
```

The implementation uses Z3 to encode and evaluate the project constraints.

### LLM-Based Validator

```powershell
python -m src.methods.llm_based.validator --input data/test.jsonl --output outputs/llm_based/predictions.jsonl
```

Method name:

```text
llm_based
```

The final experiments use `gpt-4o-mini` with temperature 0 and seed 811 where supported. The prompt is stored in:

```text
src/methods/llm_based/prompt.txt
```

Raw LLM responses are recorded in:

```text
outputs/llm_based/raw_responses.jsonl
```

The LLM receives only leakage-safe candidate information and may return only the seven supported error labels.

## Common Prediction Format

All methods return the same prediction structure.

Example:

```json
{
  "case_id": "CASE_A19F03D28B11",
  "method": "rule_based",
  "predicted_valid": false,
  "errors": [
    {
      "error_type": "FK_TARGET_NOT_KEY",
      "entity": "orders",
      "attribute": "user_id",
      "relationship": "fk_001_orders_to_users",
      "message": "Foreign key references an attribute that is not a key."
    }
  ],
  "runtime_ms": 2.4
}
```

The full prediction schema is:

```text
schemas/prediction.schema.json
```

## Leakage Prevention

Validators must not receive or use:

- `ground_truth`;
- mutation labels;
- mutation seeds;
- `error_count`;
- answer-bearing case IDs; or
- source provenance as an answer shortcut.

The shared I/O layer removes protected information before method execution. The test suite also checks leakage-related behavior for the shared interface and method implementations.

## Shared Evaluation

Final comparison metrics are computed centrally by:

```text
src/evaluation/metrics.py
src/evaluation/evaluate.py
src/evaluation/compare_methods.py
```

The evaluator verifies exact case-ID alignment before scoring the prediction files.

Implemented metrics include:

- validity accuracy;
- precision;
- recall / sensitivity;
- specificity;
- balanced accuracy;
- F1 score;
- Matthews correlation coefficient (MCC);
- false-positive rate;
- per-error precision, recall, specificity, and F1;
- macro precision, macro recall, and macro-F1;
- exact error-type-set accuracy;
- exact localized-error-set accuracy;
- localization accuracy;
- mean, median, 95th-percentile, and maximum runtime.

For validity metrics, **invalid** is treated as the positive class.

Run the centralized evaluation with:

```powershell
python -m src.evaluation.evaluate --input data/test.jsonl --predictions outputs/rule_based/predictions.jsonl outputs/constraint_solver/predictions.jsonl outputs/llm_based/predictions.jsonl --overwrite
```

To generate the method-ranking summary:

```powershell
python -m src.evaluation.compare_methods
```

Main outputs:

```text
results/metrics.csv
results/per_error_metrics.csv
results/method_rankings.csv
```

Publication-quality figures are written under:

```text
results/figures/
```

Current figure set:

```text
01_overall_performance.png / .pdf
02_per_error_f1_heatmap.png / .pdf
03_validity_confusion_matrices.png / .pdf
04_sensitivity_specificity.png / .pdf
05_runtime_efficiency.png / .pdf
```

## Final Held-Out Test Results

All three methods were evaluated on the same **210-case held-out test set** containing 105 valid and 105 invalid designs.

| Metric | Rule-Based | Constraint Solver | LLM-Based |
|---|---:|---:|---:|
| Accuracy | 0.995 | 0.967 | 0.638 |
| Precision | 1.000 | 1.000 | 0.581 |
| Recall / Sensitivity | 0.990 | 0.933 | 0.990 |
| Specificity | 1.000 | 1.000 | 0.286 |
| F1 | 0.995 | 0.966 | 0.732 |
| Macro-F1 | 0.995 | 0.944 | 0.482 |
| MCC | 0.991 | 0.935 | 0.389 |
| Exact error-type set accuracy | 0.995 | 0.948 | 0.329 |
| Exact localized-error-set accuracy | 0.905 | 0.857 | 0.248 |
| Localization accuracy | 0.810 | 0.752 | 0.476 |
| Mean runtime per case | 0.186 ms | 23.5 ms | 4.58 s |

Validity confusion counts:

| Method | True Valid | False Positive | False Negative | True Invalid |
|---|---:|---:|---:|---:|
| Rule-Based | 105 | 0 | 1 | 104 |
| Constraint Solver | 105 | 0 | 7 | 98 |
| LLM-Based | 30 | 75 | 1 | 104 |

The deterministic rule-based method achieved the strongest overall performance and the lowest runtime. The constraint solver also performed strongly, with its main weakness concentrated in the cardinality-uniqueness error class. The LLM achieved very high sensitivity for invalid cases but low specificity, indicating substantial over-detection of errors in valid designs.

These results characterize performance on this project's seven predefined logical error classes and controlled single-error benchmark. They should not be interpreted as accuracy on every possible ER-design error.

## Per-Error Summary

Per-error F1 scores on the held-out test set:

| Error Class | Rule-Based | Constraint Solver | LLM-Based |
|---|---:|---:|---:|
| `FK_TARGET_NOT_KEY` | 1.000 | 1.000 | 0.686 |
| `FK_WRONG_ENTITY` | 1.000 | 1.000 | 0.839 |
| `COMPOSITE_FK_INCOMPLETE` | 0.966 | 0.966 | 0.348 |
| `CARDINALITY_UNIQUENESS_CONFLICT` | 1.000 | 0.643 | 0.167 |
| `PARTICIPATION_OPTIONALITY_CONFLICT` | 1.000 | 1.000 | 0.338 |
| `IDENTIFYING_RELATIONSHIP_KEY_ERROR` | 1.000 | 1.000 | 0.302 |
| `MISSING_REQUIRED_RELATIONSHIP` | 1.000 | 1.000 | 0.698 |

## Tests

Run the complete test suite from the repository root:

```powershell
pytest -v
```

Current final integration status:

```text
173 passed
```

The suite covers:

- ER-case and prediction schema validation;
- shared JSON/JSONL I/O;
- shared validator-interface behavior;
- SchemaPile import and normalization;
- controlled error injection;
- benchmark balance and integrity;
- repository-level split isolation;
- source-schema non-reuse;
- rule-based validation;
- constraint-solver validation;
- LLM prompt/output behavior and leakage checks; and
- centralized evaluation metrics and output generation.

## Shared Architecture

### `src/core/models.py`

Defines the shared ER and prediction data models.

### `src/core/io.py`

Handles JSON/JSONL loading, schema validation, dataclass conversion, prediction I/O, and removal of protected ground-truth fields before validation.

### `src/core/validator_interface.py`

Defines the shared `BaseValidator` contract.

### `src/core/constants.py`

Defines the official method names, seven error labels, cardinalities, and other shared constants.

## API Keys

Do not commit API keys.

Create `.env` locally from `.env.example` and set:

```text
OPENAI_API_KEY=your_key_here
```

The `.env` file is excluded through `.gitignore`.

## Known Scope and Limitations

The current project intentionally focuses on seven predefined logical error categories in Information Engineering / Crow's-Foot ER designs.

Current limitations include:

- the primary benchmark contains one controlled error per invalid case;
- arbitrary human-authored design mistakes outside the seven-class taxonomy are not evaluated;
- diagram-image recognition is outside scope because evaluation uses structured JSON/JSONL;
- complete normalization analysis is outside scope;
- the system does not attempt to repair every detected error;
- the LLM method depends on an external API and its measured runtime includes end-to-end inference/network latency.

Potential future extensions include multi-error stress tests, additional ER constraints, manually curated human-authored invalid cases, richer semantic requirements, and additional diagram families.

## Documentation

```text
docs/project_scope.md
docs/data_format.md
docs/error_taxonomy.md
docs/method_interface.md
```

## Collaboration

Before making changes:

```powershell
git pull
```

Before merging or submitting:

```powershell
pytest -v
```

Do not independently modify the benchmark construction, shared schemas, taxonomy, or core interfaces without coordinating with the team.

## Project Principle

All three methods solve the **same validation problem on the same held-out real-world-derived benchmark** using the same normalized representation, seven-class taxonomy, output contract, leakage controls, and centralized evaluation definitions.

## Citation

```text
Dohmen, T., Geacu, R., Hulsebos, M., & Schelter, S. (2024).
SchemaPile: A Large Collection of Relational Database Schemas.
Proceedings of the ACM on Management of Data, 2(3), Article 172.
https://doi.org/10.1145/3654975
```

SchemaPile-Perm:

```text
https://doi.org/10.5281/zenodo.12682521
```
