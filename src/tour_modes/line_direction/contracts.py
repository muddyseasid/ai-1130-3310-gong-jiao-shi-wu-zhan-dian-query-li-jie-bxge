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


POLICY = "识别线路与明确方向，方向命中需位于往、向或开往的语义前缀后。"
STAGE = "line_direction"


class LineDirection(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    rider_text: StrictStr
    bus_lines: dict[str, JsonValue]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(
            not isinstance(branches, dict) or not code.strip()
            for code, branches in self.bus_lines.items()
        ):
            raise ValueError("线路词表缺方向字典")
        if len(self.bus_lines) > 500:
            raise ValueError("请按车队范围加载线路信息")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> LineDirection:
    try:
        return LineDirection.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = LineDirection.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
