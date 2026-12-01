from .contracts import TripBoundary


def calculate(request: TripBoundary) -> dict:
    rider_text = request.rider_text
    clock_spans = request.clock_spans
    service_day = request.service_day
    cutover = request.cutover
    if service_day < 1 or not 0 <= cutover < 1440:
        raise ValueError("invalid operating calendar")
    points = {entry["minute"] for entry in clock_spans}
    previous = "昨天" in rider_text or "昨晚" in rider_text
    current = "今天" in rider_text or "今晚" in rider_text
    if len(points) != 1 or (previous and current):
        return {"trip_time": {"state": "CLARIFY_CLOCK", "minute": None, "operating_day": None}}
    minute = next(iter(points))
    if type(minute) is not int or not 0 <= minute < 1440:
        raise ValueError("invalid rider clock")
    calendar_day = service_day - int(previous)
    operating_day = calendar_day - int(minute < cutover)
    return {
        "trip_time": {
            "state": "RESOLVED",
            "minute": minute,
            "operating_day": operating_day,
            "calendar_day": calendar_day,
        }
    }


def review(request: TripBoundary, output: dict) -> dict:
    if not (output["trip_time"]["minute"] is None or 0 <= output["trip_time"]["minute"] < 1440):
        raise ValueError("trip_boundary" + " 结果无法与业务输入对账")
    result = {
        "resolved_trip_minute": output["trip_time"]["minute"],
        "follows_previous_service_day": output["trip_time"]["operating_day"] is not None
        and output["trip_time"]["operating_day"] < request.service_day,
        "unique_report_clocks": len({row["minute"] for row in request.clock_spans}),
    }
    return result
