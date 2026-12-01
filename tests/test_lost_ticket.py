from copy import deepcopy

import pytest
from tour_modes.lost_ticket.service import execute, inspect, schema
from tour_modes.lost_ticket.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "service_route": {"status": "ROUTE_KNOWN", "line": "K17", "direction": "OUT"},
    "station_candidates": [
        {"alias": "老码头·西口", "code": "P8", "direction": "OUT", "garage": "江岸", "line": "K17"}
    ],
    "trip_time": {"state": "RESOLVED", "minute": 1435, "operating_day": 157, "calendar_day": 157},
    "max_stations": 2,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_lost_ticket_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "decision") == "SEND_LOST_PROPERTY_TICKET"
    assert value_at(payload, "stations") == ["P8"]
    assert value_at(payload, "dispatch_date") == 157


def test_unknown_station_yields_no_dispatch_even_with_known_trip(inputs):
    amendment = {"station_candidates": []}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "decision") == "REQUEST_TRIP_DETAILS"
    assert value_at(payload, "facilities") == []


def test_garage_scope_cannot_override_ambiguous_line(inputs):
    amendment = {"service_route": {"status": "AMBIGUOUS_LINE", "line": None}}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "decision") == "REQUEST_TRIP_DETAILS"
    assert value_at(payload, "reasons") == ["AMBIGUOUS_LINE"]


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "lost_ticket"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["service_route"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "service_route"
    assert "service_route" in schema()["required"]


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
