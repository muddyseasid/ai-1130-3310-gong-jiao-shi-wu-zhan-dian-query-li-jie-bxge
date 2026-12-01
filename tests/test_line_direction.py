from copy import deepcopy

import pytest
from tour_modes.line_direction.service import execute, inspect, schema
from tour_modes.line_direction.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "rider_text": "昨晚 23:55,K17 往滨江,在 老码头·西口 丢伞",
    "bus_lines": {"K17": {"滨江": "OUT", "车场": "IN"}},
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_line_direction_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "service_route.line") == "K17"
    assert value_at(payload, "service_route.direction") == "OUT"


def test_crossing_line_number_has_no_partial_match(inputs):
    amendment = {"rider_text": "K170 往滨江"}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "service_route.status") == "NO_LINE"


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "line_direction"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["rider_text"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "rider_text"
    assert "rider_text" in schema()["required"]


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
