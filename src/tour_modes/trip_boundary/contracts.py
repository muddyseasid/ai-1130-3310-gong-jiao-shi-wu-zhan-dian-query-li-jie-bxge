from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import NotRequired, TypedDict


POLICY = "解析服务日为运营班次切日；时间或昨天/今天互相冲突时不给出确切班次。"
STAGE = "trip_boundary"


class ClockSpansRow(TypedDict):
    minute: StrictInt
    span: NotRequired[list[JsonValue]]


class TripBoundary(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    rider_text: StrictStr
    clock_spans: list[ClockSpansRow]
    service_day: StrictInt
    cutover: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(not 0 <= point["minute"] < 1440 for point in self.clock_spans):
            raise ValueError("有效时刻须处于自然日内")
        if self.service_day > 4_000_000:
            raise ValueError("车务日历超出转换范围")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> TripBoundary:
    try:
        return TripBoundary.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = TripBoundary.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
