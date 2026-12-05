# Automated ER Diagram Validation - Project Scope

## 1. Project Title

**Automated Detection of Non-Trivial Integrity and Relationship Errors in ER Diagrams: A Comparison of Rule-Based, Constraint-Solver, and LLM-Based Validation**

## 2. Project Focus

This project develops and evaluates automated methods for determining whether an Information Engineering / Crow's-Foot Entity-Relationship (ER) design satisfies predefined logical rules and integrity constraints.

The project follows the **Defense Line - Automated Logical Diagram Validation** theme and focuses on non-trivial logical schema and relationship errors rather than cosmetic layout or drawing syntax.

The benchmark is derived from **real-world relational schemas in SchemaPile-Perm**, the permissively licensed subset of the SchemaPile corpus introduced by Dohmen et al. (2024).

This project uses SchemaPile as a real-world data source. It does **not** replicate the original SchemaPile experiments.

## 3. Diagram Type

The project evaluates one diagram family:

**Information Engineering / Crow's-Foot ER diagrams**

SchemaPile relational metadata is normalized into a common ER representation containing:

- entities/tables;
- attributes/columns;
- primary-key membership;
- foreign-key membership and references;
- uniqueness;
- nullability;
- parent/child relationships;
- derived cardinalities;
- identifying-relationship information; and
- relationship requirements.

ORM, UML, and Chen notation are outside the experimental comparison.

## 4. Validation Goal

Given a normalized ER case containing:

1. entities and attributes;
2. primary-key definitions;
3. foreign-key definitions;
4. relationship structure;
5. cardinality and participation information;
6. identifying-relationship information; and
7. stated design requirements,

a validator must determine:

- whether the candidate design is logically valid under the project taxonomy; and
- which error type or error types are present.

Detection is the primary project objective. Automatic repair of every detected error is outside the current scope.

All three methods solve the same validation task.

## 5. Real-World Data Source

The source dataset is **SchemaPile-Perm v0.2**.

SchemaPile was introduced in:

> Till Dohmen, Radu Geacu, Madelon Hulsebos, and Sebastian Schelter. 2024. *SchemaPile: A Large Collection of Relational Database Schemas*. Proceedings of the ACM on Management of Data, 2(3), Article 172. DOI: 10.1145/3654975.

Dataset release:

- SchemaPile-Perm v0.2
- Zenodo DOI: `10.5281/zenodo.12682521`
- Project website: `https://schemapile.github.io/`
- Raw permissive subset: **22,989 schemas**
- Approximately **199,000 tables**

The project downloads the published `schemapile-perm.json.gz` file. The raw dataset is reproducible and is not intended to be committed to this repository.

## 6. Reference-Case Construction

The project does not assume that every real-world SchemaPile schema is automatically a perfect database design.

Instead, the import pipeline creates a **reference-consistent subset** that can be represented faithfully by the project's shared `ERCase` format and used for controlled-error experiments.

The production importer screened all **22,989 SchemaPile-Perm schemas**.

After conservative filtering:

- **7,366 reference-consistent schemas** were accepted;
- the accepted pool came from **5,897 distinct source repositories**; and
- **15,623 schemas** were excluded because they did not satisfy the current representability/filtering rules.

The filtering pipeline requires, among other checks:

- at least 2 tables;
- no more than 20 tables;
- at least one primary key;
- at least one foreign key;
- no more than 60 columns per table;
- no more than 200 total columns per schema;
- no more than 30 foreign keys;
- usable GitHub repository provenance;
- referenced tables and columns to exist;
- foreign-key arity to be internally consistent;
- foreign-key targets to be representable as a primary/candidate key;
- no self-referential foreign keys in the current benchmark;
- no ambiguous case-insensitive table/column names; and
- no incompatible multiple FK mappings for the same child-parent pair.

These are project-specific experimental filters. They are not judgments that rejected schemas are inherently incorrect.

## 7. Relationship Derivation

SchemaPile is a relational-schema corpus, not a Crow's-Foot diagram corpus. ER relationship properties are therefore derived deterministically.

For each foreign key:

- the referenced table becomes the parent entity;
- the referencing table becomes the child entity;
- a non-null FK implies mandatory child-to-parent participation (`1`);
- a nullable FK implies optional child-to-parent participation (`0..1`);
- a unique FK implies at most one child per parent (`0..1`);
- a non-unique FK permits many children per parent (`0..*`); and
- if all local FK columns participate in the child's primary key, the relationship is marked identifying.

These rules are part of this project's normalization protocol and are applied consistently to all methods.

## 8. Error Taxonomy

The benchmark contains seven logical error classes:

1. `FK_TARGET_NOT_KEY`
2. `FK_WRONG_ENTITY`
3. `COMPOSITE_FK_INCOMPLETE`
4. `CARDINALITY_UNIQUENESS_CONFLICT`
5. `PARTICIPATION_OPTIONALITY_CONFLICT`
6. `IDENTIFYING_RELATIONSHIP_KEY_ERROR`
7. `MISSING_REQUIRED_RELATIONSHIP`

Definitions and controlled mutations are specified in:

```text
docs/error_taxonomy.md
```

## 9. Eligibility Audit

Every accepted reference case is audited to determine which controlled mutations can be applied generically.

Production eligibility counts:

| Error Type | Eligible Reference Cases |
|---|---:|
| `FK_TARGET_NOT_KEY` | 4,476 |
| `FK_WRONG_ENTITY` | 5,681 |
| `COMPOSITE_FK_INCOMPLETE` | 394 |
| `CARDINALITY_UNIQUENESS_CONFLICT` | 966 |
| `PARTICIPATION_OPTIONALITY_CONFLICT` | 7,282 |
| `IDENTIFYING_RELATIONSHIP_KEY_ERROR` | 2,164 |
| `MISSING_REQUIRED_RELATIONSHIP` | 7,366 |

The generated report is stored at:

```text
data/audits/eligibility_report.json
```

## 10. Final Production Benchmark

The final benchmark contains:

- **1,400 total cases**
- **700 valid reference cases**
- **700 controlled single-error invalid cases**
- **7 error categories**
- **100 invalid cases per error category**

| Split | Valid | Invalid | Total |
|---|---:|---:|---:|
| Train | 490 | 490 | 980 |
| Dev | 105 | 105 | 210 |
| Test | 105 | 105 | 210 |
| **Total** | **700** | **700** | **1,400** |

Each error category contributes:

- 70 train cases;
- 15 development cases; and
- 15 test cases.

The primary benchmark intentionally uses one controlled error per invalid case so that per-error performance can be measured without ambiguity.

**Multi-error stress testing is reserved for future work and is not part of the primary benchmark used for the final comparison.**

## 11. Split and Leakage Control

The benchmark is split by **source GitHub repository**, not by individual schema.

A deterministic hash assigns each repository to:

- 70% train;
- 15% development; and
- 15% test.

All schemas from the same repository remain in one split.

The final benchmark also enforces:

- no source SchemaPile schema is reused more than once;
- a schema used to construct an invalid benchmark case is not also used as a valid benchmark case; and
- the same source schema cannot cross splits.

Method-facing inputs must also hide answer-bearing construction information. Ground truth, mutation labels, error counts, mutation seeds, and label-encoding case IDs must not be exposed to validators.

## 12. Ground-Truth Construction

Invalid cases are produced through **controlled structural mutation of real-world reference schemas**.

The underlying schema is real-world-derived; the controlled mutation supplies exact benchmark ground truth.

For each invalid case, the benchmark records the intended taxonomy label and affected component for evaluation only.

The final benchmark v2.0 uses **single-error invalid cases only**.

This design supports clean measurement of:

- validity detection;
- error-type identification; and
- error localization.

Multi-error interaction, arbitrary human-authored mistakes, and additional error families are left for future evaluation.

## 13. Methods

Three methods solve the same validation problem.

### Method 1 - Deterministic Rule-Based Validator

The ER structure is checked with explicit deterministic rules over keys, foreign keys, relationships, cardinalities, nullability, uniqueness, identifying relationships, and stated requirements.

The method is deterministic, requires no external service, and produces standardized predictions using the shared taxonomy.

### Method 2 - Formal Constraint-Solver Validator

The ER structure and requirements are translated into logical constraints and evaluated using Z3.

The method uses satisfiability/constraint reasoning to identify violations while returning predictions in the same shared format as the other methods.

### Method 3 - LLM-Based Validator

A large language model receives the same normalized, leakage-free candidate ER information and returns a structured prediction using the shared taxonomy.

The final experiment uses `gpt-4o-mini` with temperature 0 and seed 811 where supported. The prompt template is versioned in:

```text
src/methods/llm_based/prompt.txt
```

## 14. Shared Input Requirement

All three methods receive equivalent normalized ER information.

The canonical experimental input is JSON/JSONL.

PlantUML and PNG files may be generated for visualization, manual inspection, report figures, and examples, but are not the authoritative evaluation representation.

No method may use test ground truth or answer-bearing construction metadata during prediction.

## 15. Shared Output Requirement

Every method produces the same prediction structure:

- case ID;
- method name;
- predicted validity;
- detected error label(s);
- affected entity/attribute/relationship where applicable;
- explanatory message; and
- runtime.

The exact schema is:

```text
schemas/prediction.schema.json
```

This shared output contract allows all methods to be evaluated by one central pipeline.

## 16. Generalization Requirement

Validation code must not contain:

- special handling for entity names such as `CUSTOMER`, `ORDER`, or `STUDENT`;
- fixed SchemaPile repository names;
- fixed case IDs;
- hard-coded answers; or
- source-schema-specific mappings.

Validation must operate on generic schema structure and requirements.

As long as an input follows the defined schema, the software is intended to process it without case-specific code.

## 17. Evaluation

All three methods are evaluated on the same held-out **210-case test set** containing:

- 105 valid cases; and
- 105 invalid cases, with 15 invalid examples from each of the seven error classes.

Final comparison metrics are computed centrally.

Implemented metrics include:

- valid/invalid accuracy;
- precision;
- recall / sensitivity;
- specificity;
- balanced accuracy;
- F1 score;
- Matthews correlation coefficient (MCC);
- false-positive rate;
- macro precision;
- macro recall;
- macro-F1;
- per-error precision, recall, specificity, and F1;
- exact error-type-set accuracy;
- exact localized-error-set accuracy;
- localization accuracy; and
- runtime summaries.

Runtime summaries include mean, median, 95th percentile, and maximum runtime per case.

For validity classification, **invalid** is treated as the positive class.

## 18. Final Held-Out Results

Final held-out test performance:

| Metric | Rule-Based | Constraint Solver | LLM-Based |
|---|---:|---:|---:|
| Accuracy | 0.995 | 0.967 | 0.638 |
| Precision | 1.000 | 1.000 | 0.581 |
| Recall / Sensitivity | 0.990 | 0.933 | 0.990 |
| Specificity | 1.000 | 1.000 | 0.286 |
| F1 | 0.995 | 0.966 | 0.732 |
| Macro-F1 | 0.995 | 0.944 | 0.482 |
| MCC | 0.991 | 0.935 | 0.389 |
| Exact error-type-set accuracy | 0.995 | 0.948 | 0.329 |
| Exact localized-error-set accuracy | 0.905 | 0.857 | 0.248 |
| Localization accuracy | 0.810 | 0.752 | 0.476 |
| Mean runtime per case | 0.186 ms | 23.5 ms | 4.58 s |

Validity confusion counts:

| Method | True Valid | False Positive | False Negative | True Invalid |
|---|---:|---:|---:|---:|
| Rule-Based | 105 | 0 | 1 | 104 |
| Constraint Solver | 105 | 0 | 7 | 98 |
| LLM-Based | 30 | 75 | 1 | 104 |

The rule-based method achieved the strongest overall performance and the lowest runtime. The constraint solver also achieved strong overall performance, with its largest per-error weakness on `CARDINALITY_UNIQUENESS_CONFLICT`. The LLM achieved high sensitivity but low specificity, showing a strong tendency to over-detect errors in valid cases.

The results apply to the seven predefined logical error categories in the current controlled benchmark and should not be generalized to every possible ER-design error.

## 19. Experimental Fairness

The final comparison uses the following controls:

1. all methods receive the same test cases;
2. all methods use the same seven-error taxonomy;
3. all methods produce predictions using the same prediction schema;
4. test ground truth is hidden during prediction;
5. mutation/construction metadata is hidden;
6. source repositories do not cross splits;
7. the same source schema is not reused across final cases;
8. final metrics are computed centrally;
9. LLM prompts and model settings are documented; and
10. runtime is recorded through the shared prediction interface.

The centralized evaluator also verifies prediction case-ID alignment before scoring.

## 20. Out of Scope and Current Limitations

The current project does not attempt to:

- recognize arbitrary ER diagrams directly from screenshots;
- validate UML, ORM, and Chen diagrams simultaneously;
- perform complete normalization analysis;
- repair every detected error;
- infer semantics absent from both structure and requirements;
- train a multimodal model from scratch; or
- reproduce the original SchemaPile experiments.

Additional limitations of the current experiment include:

- the primary benchmark contains one controlled error per invalid case;
- the seven-class taxonomy does not represent every possible database-design mistake;
- arbitrary human-authored invalid ER designs are not a separate evaluation set; and
- LLM runtime includes external API/network latency and therefore is not a pure local-compute comparison.

These limitations are discussed as boundaries of the current experimental scope rather than hidden assumptions.

## 21. Team Responsibilities

### Benchmark / Integration / Evaluation Lead

Responsible for:

- SchemaPile acquisition;
- filtering and normalization;
- eligibility auditing;
- controlled error injection;
- repository-grouped benchmark construction;
- shared schemas and core interfaces;
- centralized evaluation;
- result aggregation; and
- report integration.

### Rule-Based Method Owner

Responsible for the deterministic validator, method-specific tests, rule documentation, and standardized predictions.

### Constraint-Solver Method Owner

Responsible for formal logical representation, Z3 implementation, method-specific tests, and standardized predictions.

### LLM Method Owner

Responsible for LLM validation, prompt design, structured-output handling, method-specific tests, and standardized predictions.

## 22. Final Validation Status

The final integrated software test suite is run with:

```powershell
pytest -v
```

Current final status:

```text
173 passed
```

The test suite covers:

- schema validation;
- JSON/JSONL I/O;
- shared validator interfaces;
- SchemaPile import and normalization;
- controlled error injection;
- benchmark balance and split integrity;
- repository leakage prevention;
- source-schema non-reuse;
- rule-based validation;
- constraint-solver validation;
- LLM prompting/output behavior and leakage checks; and
- centralized evaluation metrics and result generation.

## 23. Final Deliverables

The completed technical project contains:

- reproducible SchemaPile-Perm acquisition and normalization code;
- a 1,400-case real-world-derived ER validation benchmark;
- seven controlled logical error categories;
- three independent validation approaches;
- standardized prediction outputs;
- centralized evaluation and comparison code;
- final prediction files for all three methods;
- final metrics and per-error metrics;
- publication-quality result figures in PNG and PDF format;
- toy input examples;
- automated tests; and
- project documentation describing input, output, assumptions, commands, and scope.

The research paper and presentation summarize these artifacts and interpret the final comparison.
