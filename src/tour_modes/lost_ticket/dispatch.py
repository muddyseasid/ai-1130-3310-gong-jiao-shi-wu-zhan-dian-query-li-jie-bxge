from .contracts import LostTicket


def handoff(request: LostTicket, outcome: dict) -> dict:
    """生成分站联查的派发队列，追问稿保留具体缺少的线索，待补情况下不抄送车场。"""
    if outcome["decision"] == "REQUEST_TRIP_DETAILS":
        followups = {
            "NO_LINE": "请提供车辆线路号",
            "AMBIGUOUS_LINE": "请确认您上车的是哪条线路",
            "AMBIGUOUS_DIRECTION": "请确认所乘车辆驶往哪里",
            "CLARIFY_CLOCK": "请确认乘车日期及大致时间",
            "STAKEHOLDER_STATION_UNRESOLVED": "请说明上下车站及站口",
        }
        return {
            "radio_dispatches": [],
            "ask_rider": [
                followups[reason] for reason in outcome["reasons"] if reason in followups
            ],
        }
    minute = request.trip_time["minute"]
    dispatches = []
    for station in request.station_candidates:
        dispatches.append(
            {
                "depot": station["garage"],
                "platform": station["code"],
                "service_day": outcome["dispatch_date"],
                "vehicle_line": outcome["route"],
                "circulation": station["direction"],
                "incident_clock": f"{minute // 60:02d}:{minute % 60:02d}"
                if minute is not None
                else None,
            }
        )
    return {"radio_dispatches": dispatches, "ask_rider": []}
