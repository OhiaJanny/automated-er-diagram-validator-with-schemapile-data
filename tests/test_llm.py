import json

from src.core.io import prediction_to_dict, validate_prediction_dict
from src.methods.llm_based.validator import (
    LLMValidator,
    build_case_payload,
    extract_json_object,
    parse_llm_reply,
    render_prompt,
    load_prompt_template,
)


class FakeClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.prompts.append(kwargs["messages"][0]["content"])
        content = self.replies.pop(0)

        class Msg:
            pass

        msg = Msg()
        msg.content = content
        choice = Msg()
        choice.message = msg
        resp = Msg()
        resp.choices = [choice]
        resp.usage = None
        return resp


def _toy():
    from src.core.io import load_json, prepare_case_for_method

    return prepare_case_for_method(load_json("data/toy/invalid_example.json"))


def test_prompt_is_leakage_free():
    case = _toy()
    case["case_id"] = "INVALID_E01_TEST_0001"
    case["description"] = "Source repository: secret/repo"
    prompt = render_prompt(load_prompt_template(), case)
    assert "INVALID_E01" not in prompt
    assert "secret/repo" not in prompt
    assert "metadata" not in build_case_payload(case)
    assert "ground_truth" not in prompt


def test_parse_filters_unknown_labels_and_dedups():
    errors = parse_llm_reply(
        {
            "valid": False,
            "errors": [
                {"error_type": "fk_target_not_key", "entity": "a", "message": "x"},
                {"error_type": "fk_target_not_key", "entity": "a", "message": "x"},
                {"error_type": "NAMING_ISSUE", "message": "y"},
            ],
        }
    )
    assert [e.error_type for e in errors] == ["FK_TARGET_NOT_KEY"]


def test_extract_json_handles_fences():
    assert extract_json_object('```json\n{"valid": true}\n```') == {"valid": True}


def test_invalid_prediction_is_schema_valid():
    reply = json.dumps(
        {
            "valid": False,
            "errors": [
                {
                    "error_type": "FK_WRONG_ENTITY",
                    "entity": "orders",
                    "attribute": "user_id",
                    "relationship": None,
                    "message": "wrong parent",
                }
            ],
        }
    )
    validator = LLMValidator(client=FakeClient([reply]), retry_sleep=0)
    prediction = validator.validate(_toy())
    assert not prediction.predicted_valid
    assert prediction.method == "llm_based"
    validate_prediction_dict(prediction_to_dict(prediction))


def test_valid_reply_and_retry_on_garbage():
    client = FakeClient(["not json", '{"valid": true, "errors": []}'])
    validator = LLMValidator(client=client, retry_sleep=0)
    prediction = validator.validate(_toy())
    assert prediction.predicted_valid and not prediction.errors
    assert len(client.prompts) == 2


def test_failure_falls_back_to_valid_and_counts():
    validator = LLMValidator(
        client=FakeClient(["bad"] * 2), max_retries=1, retry_sleep=0
    )
    prediction = validator.validate(_toy())
    assert prediction.predicted_valid
    assert validator.failures == 1
