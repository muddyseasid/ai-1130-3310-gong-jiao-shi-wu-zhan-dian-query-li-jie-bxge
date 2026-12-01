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


POLICY = "站点、车场和运营日形成联查工单。缺线路、时间或站点时保留候选与待补条目。"
STAGE = "lost_ticket"


class StationCandidatesRow(TypedDict):
    alias: StrictStr
    code: StrictStr
    direction: StrictStr
    garage: StrictStr
    line: StrictStr


class LostTicket(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    service_route: dict[str, JsonValue]
    station_candidates: list[StationCandidatesRow]
    trip_time: dict[str, JsonValue]
    max_stations: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(not record["code"] for record in self.station_candidates):
            raise ValueError("联查候选必须含可路由站号")
        if self.max_stations > 15:
            raise ValueError("站点过多须补问而不是广播失物详情")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> LostTicket:
    try:
        return LostTicket.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = LostTicket.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
