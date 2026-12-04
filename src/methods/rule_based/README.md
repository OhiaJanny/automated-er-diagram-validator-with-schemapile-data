# Rule-Based Validator

A deterministic validator for ER designs. It reads the structure of one design
(entities, keys, foreign keys, relationships and requirements) and reports
which of the seven benchmark error classes it finds. It uses no training, no
solver and no network access.

Method name: `rule_based`

| File | Purpose |
|---|---|
| `src/methods/rule_based/validator.py` | The validator and its command line |
| `src/methods/rule_based/analyze_results.py` | Scores the validator on every split and under ablated settings |
| `tests/test_rule_based.py` | Unit tests |
| `outputs/rule_based/predictions.jsonl` | Predictions written by the command line |

## Setup

Run every command from the repository root. Tested with Python 3.12.

```bash
python -m pip install -r requirements.txt
```

## Run on the toy data

```bash
python -m src.methods.rule_based.validator --input data/toy/valid_example.json --output toy_valid.jsonl
python -m src.methods.rule_based.validator --input data/toy/invalid_example.json --output toy_invalid.jsonl
```

Each command prints one line such as
`[rule_based] wrote 1 predictions to toy_invalid.jsonl (0 failed cases)`.

Expected content of `toy_valid.jsonl`:

```json
{"case_id": "TOY_VALID_001", "method": "rule_based", "predicted_valid": true, "errors": [], "runtime_ms": 0.18}
```

Expected content of `toy_invalid.jsonl` (wrapped here for reading; the file has one line):

```json
{"case_id": "TOY_INVALID_001", "method": "rule_based", "predicted_valid": false,
 "errors": [{"error_type": "FK_TARGET_NOT_KEY",
             "message": "Foreign key tweets.business_id references business_rating.name, which is not a primary-key or unique attribute.",
             "entity": "tweets", "attribute": "business_id",
             "relationship": "fk_001_tweets_to_business_rating",
             "details": {"rule": "fk_target_not_key", "confidence": 1.0,
                         "referenced_entity": "business_rating",
                         "referenced_attribute": "name",
                         "candidate_key": ["business_id"]}}],
 "runtime_ms": 0.17}
```

`runtime_ms` varies from run to run.

## Run on a benchmark split

```bash
python -m src.methods.rule_based.validator --input data/dev.jsonl --output outputs/rule_based/predictions.jsonl
```

## Input

`--input` takes either of these:

- a `.jsonl` file with one ER case per line (`data/train.jsonl`, `data/dev.jsonl`, `data/test.jsonl`);
- a `.json` file that holds a single ER case (`data/toy/*.json`).

A case follows `schemas/er_case.schema.json`. The validator reads only
`entities`, `relationships` and `requirements`. Ground truth is removed from
every case before validation, and the case ID, description and metadata are
never used to decide the answer.

## Output

`--output` is a JSONL file with one prediction per input case, in input order.
Each line follows `schemas/prediction.schema.json`:

| Field | Meaning |
|---|---|
| `case_id` | Copied from the input case |
| `method` | Always `rule_based` |
| `predicted_valid` | `true` when no error was found |
| `errors` | One entry per error found; empty for a valid design |
| `errors[].error_type` | One of the seven labels below |
| `errors[].entity`, `attribute`, `relationship` | Where the error is |
| `errors[].message` | One-sentence explanation |
| `errors[].details` | The rule that fired, its confidence and supporting facts |
| `runtime_ms` | Time spent on the case |

The exit code is `0` when every case was processed and `1` when a case raised
an exception. Such a case is reported on stderr and written as valid, so the
output always has one line per case.

## Parameters

| Option | Meaning |
|---|---|
| `--input PATH` | Required. Input file, see Input |
| `--output PATH` | Required. Predictions file; parent folders are created |
| `--disable-rule LABEL` | Turn one rule off. Repeat the option to turn off several |
| `--config JSON` | Rule settings, as an inline JSON object or the path of a JSON file |

Settings accepted by `--config`:

| Setting | Default | Meaning |
|---|---|---|
| `use_requirements` | `true` | Use the structured fields of each requirement |
| `use_requirement_text` | `true` | Fall back to entity names in the requirement text when the structured fields are missing |
| `treat_unique_as_key` | `true` | A non-key column marked unique is an acceptable foreign-key target |
| `single_column_pk_implies_unique` | `false` | Treat a single-column primary key as unique even without the unique mark |
| `suppress_cascades` | `true` | Report only the root cause when one defect triggers several rules |
| `name_tiebreak` | `true` | Use column names to break ties between candidate foreign keys |
| `report_unsupported_relationship` | `true` | Report a declared relationship that no foreign key supports |
| `synthesize_missing_relationship_name` | `false` | Name an absent relationship `<parent>_<child>` instead of leaving it empty |
| `check_reverse_cardinality` | `false` | Also report a "many" relationship whose foreign key is unique |
| `check_reverse_optionality` | `false` | Also report an optional relationship whose foreign key is not nullable |
| `check_reverse_identifying` | `false` | Also report a non-identifying relationship whose foreign key is in the child key |
| `min_confidence` | `0.0` | Drop findings below this confidence |

Examples:

```bash
# Turn two rules off
python -m src.methods.rule_based.validator --input data/dev.jsonl --output ablation.jsonl \
    --disable-rule FK_WRONG_ENTITY --disable-rule COMPOSITE_FK_INCOMPLETE

# Report every rule that fires, without cascade suppression
python -m src.methods.rule_based.validator --input data/dev.jsonl --output no_suppression.jsonl \
    --config '{"suppress_cascades": false}'
```

## Rules

| Label | Fires when |
|---|---|
| `FK_TARGET_NOT_KEY` | A foreign key points at a column that is not a key or unique |
| `FK_WRONG_ENTITY` | A foreign key points at a table that no relationship explains |
| `COMPOSITE_FK_INCOMPLETE` | The foreign key covers only part of a composite parent key |
| `CARDINALITY_UNIQUENESS_CONFLICT` | At most one child is allowed, but the foreign key is not unique |
| `PARTICIPATION_OPTIONALITY_CONFLICT` | A parent is required, but the foreign key can be null |
| `IDENTIFYING_RELATIONSHIP_KEY_ERROR` | The relationship is identifying, but the foreign key is not in the child key |
| `MISSING_REQUIRED_RELATIONSHIP` | A required or declared relationship has no foreign key behind it |

## Results

Reproduce every number in this section with:

```bash
python -m src.methods.rule_based.analyze_results
```

The script runs the validator on all three splits under 15 configurations
and takes a few minutes.

These are preliminary, method-level numbers for checking this validator.
The script is not the shared evaluation code: the final metrics and the
comparison between methods come from `src/evaluation/` and belong under
`results/`, and may differ slightly from the numbers here.

The rules were developed on the train and dev splits. The test split was
scored in aggregate only.

### Overall

| Split | Cases | Valid/invalid correct | Exact error-type set | Type and location correct | False positives on valid | False negatives on invalid | Mean runtime |
|---|---|---|---|---|---|---|---|
| train | 980 | 979 (99.9%) | 979 (99.9%) | 893 (91.1%) | 0 | 1 | 0.14 ms |
| dev | 210 | 210 (100%) | 210 (100%) | 192 (91.4%) | 0 | 0 | 0.14 ms |
| test | 210 | 209 (99.5%) | 209 (99.5%) | 190 (90.5%) | 0 | 1 | 0.13 ms |
| All | 1400 | 1398 (99.9%) | 1398 (99.9%) | 1275 (91.1%) | 0 | 2 | |

- Valid/invalid correct: `predicted_valid` equals the ground-truth `valid`.
- Exact error-type set: the set of predicted error types equals the ground-truth set.
- Type and location correct: every error also matches on entity, attribute and relationship name.

No case took longer than 3 ms.

### Per error type

All splits combined, 100 invalid cases per type, counted per case.

| Error type | Detected | Extra | Missed | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| `FK_TARGET_NOT_KEY` | 100 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| `FK_WRONG_ENTITY` | 100 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| `COMPOSITE_FK_INCOMPLETE` | 98 | 0 | 2 | 1.000 | 0.980 | 0.990 |
| `CARDINALITY_UNIQUENESS_CONFLICT` | 100 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| `PARTICIPATION_OPTIONALITY_CONFLICT` | 100 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| `IDENTIFYING_RELATIONSHIP_KEY_ERROR` | 100 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| `MISSING_REQUIRED_RELATIONSHIP` | 100 | 0 | 0 | 1.000 | 1.000 | 1.000 |

### Effect of the settings

All splits combined. Each row changes one setting from its default.

| Setting | Valid/invalid correct | Exact error-type set | False positives | False negatives |
|---|---|---|---|---|
| Default | 99.9% | 99.9% | 0 | 2 |
| `suppress_cascades = false` | 99.9% | 90.4% | 0 | 2 |
| `single_column_pk_implies_unique = true` | 96.8% | 96.8% | 0 | 45 |
| `treat_unique_as_key = false` | 99.4% | 97.7% | 9 | 0 |
| `use_requirements = false` | 97.6% | 95.8% | 25 | 9 |

- Without cascade suppression the same defects are found, but 133 cases
  get one extra error type that ground truth does not list.
- With `single_column_pk_implies_unique = true`, 43 cardinality cases are
  missed. In all of them the foreign key is the child's only primary-key
  column, and the benchmark has removed its `unique` mark.
- `name_tiebreak`, `report_unsupported_relationship` and
  `synthesize_missing_relationship_name` change none of these numbers.

### Effect of each rule

All splits combined, one rule turned off with `--disable-rule`.

| Rule turned off | Valid/invalid correct | Exact error-type set | False negatives |
|---|---|---|---|
| None | 99.9% | 99.9% | 2 |
| `FK_TARGET_NOT_KEY` | 92.8% | 92.7% | 101 |
| `FK_WRONG_ENTITY` | 99.9% | 92.7% | 2 |
| `COMPOSITE_FK_INCOMPLETE` | 94.7% | 92.9% | 74 |
| `CARDINALITY_UNIQUENESS_CONFLICT` | 92.8% | 92.7% | 101 |
| `PARTICIPATION_OPTIONALITY_CONFLICT` | 92.7% | 92.7% | 102 |
| `IDENTIFYING_RELATIONSHIP_KEY_ERROR` | 93.1% | 92.7% | 97 |
| `MISSING_REQUIRED_RELATIONSHIP` | 92.7% | 92.7% | 102 |

Each rule accounts for the 100 cases of its own type. Without the
`FK_WRONG_ENTITY` rule those cases are still reported as invalid, under
`MISSING_REQUIRED_RELATIONSHIP`.

### The 2 missed cases

Both are `COMPOSITE_FK_INCOMPLETE` cases predicted valid, one in train and
one in test. In the train case the parent has a single-column primary key
and the original foreign key referenced two attributes that are each unique
on their own, so the remaining reference is structurally legal. The test
case was not inspected.

### The 123 location mismatches

These cases have the correct error type, but the attribute or relationship
name differs from ground truth.

| Error type | Cases | Cause |
|---|---|---|
| `MISSING_REQUIRED_RELATIONSHIP` | 100 | Ground truth names the removed relationship (and, in 71 cases, the removed foreign-key attribute), which are not in the input |
| `COMPOSITE_FK_INCOMPLETE` | 17 | Ground truth names the removed child attribute; the validator reports a different attribute |
| `FK_WRONG_ENTITY` | 6 | The validator blames a different foreign-key column than ground truth |

## Use from Python

```python
from src.core.io import load_method_inputs
from src.methods.rule_based.validator import RuleBasedValidator, RuleConfig

validator = RuleBasedValidator(RuleConfig(suppress_cascades=False))

for case in load_method_inputs("data/dev.jsonl"):
    prediction = validator.validate(case)
    print(prediction.case_id, prediction.predicted_valid)
```

## Tests

```bash
pytest tests/test_rule_based.py -v
```

## Limits

- Uniqueness is read from the `unique` mark. The benchmark marks every
  single-column primary key as unique, so a lone key column without the mark is
  treated as not unique. Set `single_column_pk_implies_unique` to `true` for
  data that does not follow this convention.
- An incomplete composite foreign key cannot be detected when the parent key is
  a single column and the original foreign key referenced two separately unique
  non-key columns: the remaining reference is structurally legal.
- The rules were developed on the train and dev splits only.
