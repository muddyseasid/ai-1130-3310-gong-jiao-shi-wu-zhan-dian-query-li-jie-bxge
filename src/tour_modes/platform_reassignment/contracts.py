from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)

from typing_extensions import TypedDict


POLICY = (
    "旧单与原留言对账一致后才允许改派；站口索引更新后停用旧站口指令，"
    "可继续查询的站口照旧派查，替代站口须经核准方可派单。"
)
STAGE = "platform_reassignment"


class OriginalDispatchRow(TypedDict):
    platform: StrictStr
    depot: StrictStr
    rider_note: StrictStr
    vehicle_line: StrictStr
    service_day: StrictInt


class PlatformIndexRow(TypedDict):
    old_code: StrictStr
    station_name: StrictStr
    active: bool
    new_code: StrictStr | None


class ApprovedReplacementRow(TypedDict):
    old_code: StrictStr
    platform: StrictStr
    depot: StrictStr


class ReassignmentRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    original_note: StrictStr
    original_dispatches: list[OriginalDispatchRow]
    platform_index: list[PlatformIndexRow]
    approved_replacements: list[ApprovedReplacementRow]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if not self.original_note.strip():
            raise ValueError("原留言不能为空，改派须与留言对账")
        if not self.original_dispatches:
            raise ValueError("改派单必须引用一张已发出的旧单")
        if any(not row["platform"] or not row["depot"] for row in self.original_dispatches):
            raise ValueError("旧单指令缺站口或车场，无法对账")
        if len({row["platform"] for row in self.original_dispatches}) != len(
            self.original_dispatches
        ):
            raise ValueError("旧单存在重复站口指令")
        index_codes = [row["old_code"] for row in self.platform_index]
        if len(set(index_codes)) != len(index_codes):
            raise ValueError("站口索引存在重复的旧站口编号")
        active_new_codes = {
            row["new_code"] for row in self.platform_index if row["new_code"]
        }
        if active_new_codes.intersection(index_codes):
            raise ValueError("新站口编号不能与停用或在册的旧站口编号冲突")
        approved_codes = [row["old_code"] for row in self.approved_replacements]
        if len(set(approved_codes)) != len(approved_codes):
            raise ValueError("同一旧站口只能核准一条替代站口")
        indexed = set(index_codes)
        for row in self.approved_replacements:
            if row["old_code"] not in indexed:
                raise ValueError("核准的替代站口必须对应站口索引中的旧站口")
            if not row["platform"] or not row["depot"]:
                raise ValueError("替代站口缺站号或车场，不能派单")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> ReassignmentRequest:
    try:
        return ReassignmentRequest.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = ReassignmentRequest.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
