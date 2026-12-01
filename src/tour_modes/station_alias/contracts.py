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


POLICY = "按线路和方向裁剪站点，再在该范围取最长别名并保留等长冲突。"
STAGE = "station_alias"


class StopsRow(TypedDict):
    alias: StrictStr
    code: StrictStr
    direction: StrictStr
    garage: StrictStr
    line: StrictStr


class StationAlias(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    rider_text: StrictStr
    service_route: dict[str, JsonValue]
    stops: list[StopsRow]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(not row["code"] or not row["garage"] for row in self.stops):
            raise ValueError("旧站点清单缺站号或车场")
        if len(self.stops) > 30_000:
            raise ValueError("车务查询站点集超出城市目录范围")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> StationAlias:
    try:
        return StationAlias.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = StationAlias.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
