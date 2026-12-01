from copy import deepcopy

import pytest
from tour_modes.platform_reassignment.service import execute, inspect, schema
from tour_modes.platform_reassignment.contracts import StageInputError


from conftest import value_at


# 一张旧单：P8 已在新索引中停用（有替代 P10），P12 仍是可继续查询的原站口。
BASE_INPUT = {
    "original_note": "昨晚 23:55 K17 老码头·西口 丢伞；今晨在 滨江闸口 落袋",
    "original_dispatches": [
        {
            "platform": "P8",
            "depot": "江岸",
            "rider_note": "老码头·西口 丢伞",
            "vehicle_line": "K17",
            "service_day": 157,
        },
        {
            "platform": "P12",
            "depot": "东桥",
            "rider_note": "滨江闸口 落袋",
            "vehicle_line": "K17",
            "service_day": 157,
        },
    ],
    "platform_index": [
        {"old_code": "P8", "station_name": "老码头·西口", "active": False, "new_code": "P10"},
        {"old_code": "P12", "station_name": "滨江闸口", "active": True, "new_code": None},
    ],
    "approved_replacements": [
        {"old_code": "P8", "platform": "P10", "depot": "江岸"}
    ],
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_acceptance_ticket_routes_each_platform_by_its_live_status(inputs):
    payload = execute(inputs)
    # 停用旧站口 P8 的指令失效，可继续查询的 P12 照旧查。
    assert value_at(payload, "decision") == "ISSUE_REASSIGNMENT"
    assert value_at(payload, "suspended_instructions") == ["P8"]
    assert value_at(payload, "query_platforms") == ["P12"]
    dispatches = value_at(payload, "radio_dispatches")
    assert {row["action"] for row in dispatches} == {"REASSIGN", "KEEP_QUERYING"}
    reassign = next(row for row in dispatches if row["action"] == "REASSIGN")
    assert reassign["platform"] == "P10"
    assert reassign["replaces"] == "P8"
    keep = next(row for row in dispatches if row["action"] == "KEEP_QUERYING")
    assert keep["platform"] == "P12"
    assert keep["depot"] == "东桥"


def test_renamed_but_same_platform_keeps_querying_without_new_dispatch(inputs):
    # 站名改了但还是原站口：索引里仍 active，车场照旧查，不另派。
    inputs["platform_index"][0] = {
        "old_code": "P8",
        "station_name": "老码头枢纽·西口",
        "active": True,
        "new_code": None,
    }
    inputs["approved_replacements"] = []
    payload = execute(inputs)
    assert value_at(payload, "decision") == "ISSUE_REASSIGNMENT"
    assert value_at(payload, "suspended_instructions") == []
    assert value_at(payload, "query_platforms") == ["P8", "P12"]
    assert all(row["action"] == "KEEP_QUERYING" for row in payload["radio_dispatches"])


def test_reconciliation_mismatch_blocks_the_whole_reassignment(inputs):
    # 旧单和原留言对账不符，改派不能生效。
    inputs["original_dispatches"][0]["rider_note"] = "另一条对不上的留言"
    payload = execute(inputs)
    assert value_at(payload, "decision") == "HOLD_REASSIGNMENT"
    assert value_at(payload, "reasons") == ["RECONCILIATION_MISMATCH"]
    assert value_at(payload, "radio_dispatches") == []
    assert value_at(payload, "suspended_instructions") == []


def test_partial_approval_freezes_the_sheet_to_avoid_wrong_depot(inputs):
    # 收车前只核准了一处替代站口：整单冻结，等齐核准再发。
    inputs["platform_index"][1] = {
        "old_code": "P12",
        "station_name": "滨江闸口",
        "active": False,
        "new_code": "P20",
    }
    # P8 的替代 P10 已核准，P12 的替代尚未核准。
    payload = execute(inputs)
    assert value_at(payload, "decision") == "HOLD_REASSIGNMENT"
    assert value_at(payload, "reasons") == ["REPLACEMENT_PENDING_APPROVAL"]
    assert value_at(payload, "radio_dispatches") == []
    assert value_at(payload, "pending_approvals") == ["P12"]
    assert value_at(payload, "suspended_instructions") == ["P8", "P12"]


def test_once_all_replacements_approved_the_sheet_is_issued(inputs):
    inputs["platform_index"][1] = {
        "old_code": "P12",
        "station_name": "滨江闸口",
        "active": False,
        "new_code": "P20",
    }
    inputs["approved_replacements"].append(
        {"old_code": "P12", "platform": "P20", "depot": "东桥"}
    )
    payload = execute(inputs)
    assert value_at(payload, "decision") == "ISSUE_REASSIGNMENT"
    assert value_at(payload, "pending_approvals") == []
    assert [row["platform"] for row in payload["radio_dispatches"]] == ["P10", "P20"]
    assert all(row["action"] == "REASSIGN" for row in payload["radio_dispatches"])


def test_stopped_instruction_without_any_replacement_is_suspended_and_held(inputs):
    # 停用站口没有替代方案（new_code 为空）也未核准：指令失效并挂起。
    inputs["platform_index"][0]["new_code"] = None
    inputs["approved_replacements"] = []
    payload = execute(inputs)
    assert value_at(payload, "decision") == "HOLD_REASSIGNMENT"
    assert value_at(payload, "suspended_instructions") == ["P8"]
    assert value_at(payload, "pending_approvals") == ["P8"]
    assert value_at(payload, "radio_dispatches") == []


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "platform_reassignment"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["platform_index"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "platform_index"
    assert "platform_index" in schema()["required"]


def test_duplicate_legacy_platform_is_rejected(inputs):
    inputs["original_dispatches"].append(deepcopy(inputs["original_dispatches"][0]))
    with pytest.raises(StageInputError):
        inspect(inputs)


def test_approval_for_unknown_platform_is_rejected(inputs):
    inputs["approved_replacements"][0]["old_code"] = "P999"
    with pytest.raises(StageInputError):
        inspect(inputs)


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
