from copy import deepcopy

import pytest
from tour_modes.station_alias.service import execute, inspect, schema
from tour_modes.station_alias.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "rider_text": "昨晚 23:55,K17 往滨江,在 老码头·西口 丢伞",
    "service_route": {"status": "ROUTE_KNOWN", "line": "K17", "direction": "OUT"},
    "stops": [
        {"alias": "老码头·西口", "code": "P8", "line": "K17", "direction": "OUT", "garage": "江岸"},
        {"alias": "老码头", "code": "P9", "line": "K17", "direction": "IN", "garage": "东桥"},
    ],
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_station_alias_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "station_candidates.0.code") == "P8"


def test_contrary_direction_masks_the_matching_alias(inputs):
    amendment = {
        "service_route": {"line": "K17", "direction": "IN"},
        "rider_text": "K17 往车场 老码头·西口",
    }
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "station_candidates.0.code") == "P9"


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "station_alias"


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
