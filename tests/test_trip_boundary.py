from copy import deepcopy

import pytest
from tour_modes.trip_boundary.service import execute, inspect, schema
from tour_modes.trip_boundary.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "rider_text": "昨晚 23:55,K17 往滨江,在 老码头·西口 丢伞",
    "clock_spans": [{"minute": 1435, "span": [3, 8]}],
    "service_day": 158,
    "cutover": 180,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_trip_boundary_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "trip_time.operating_day") == 157
    assert value_at(payload, "trip_time.minute") == 1435


def test_operation_cutover_boundary_belongs_to_new_trip_day(inputs):
    amendment = {"rider_text": "今天", "clock_spans": [{"minute": 180}]}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "trip_time.operating_day") == 158


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "trip_boundary"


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
