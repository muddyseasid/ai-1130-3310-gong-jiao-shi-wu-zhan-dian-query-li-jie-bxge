from copy import deepcopy

import pytest
from tour_modes.rider_note.service import execute, inspect, schema
from tour_modes.rider_note.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {"message": "昨晚 ２３:５５，K17 往滨江，在 老码头·西口 丢伞"}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_rider_note_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "clock_spans.0.minute") == 1435
    assert value_at(payload, "clock_spans.0.span") == [3, 8]


def test_full_width_clock_keeps_source_span(inputs):
    amendment = {"message": "🧳\u3000００:１０"}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "clock_spans.0.span") == [2, 7]
    assert value_at(payload, "clock_spans.0.minute") == 10


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "rider_note"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["message"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "message"
    assert "message" in schema()["required"]


def test_stage_observations_are_present_and_stable(inputs):
    stage_record = inspect(inputs)
    assert stage_record["observations"]
    assert stage_record["observations"] == inspect(inputs)["observations"]


def test_stage_never_mutates_the_request(inputs):
    pristine = deepcopy(inputs)
    first = execute(inputs)
    second = execute(inputs)
    assert inputs == pristine
    assert first == second
    assert first is not second
