from .contracts import LostTicket

from .dispatch import handoff


def calculate(request: LostTicket) -> dict:
    service_route = request.service_route
    station_candidates = request.station_candidates
    trip_time = request.trip_time
    max_stations = request.max_stations
    if max_stations < 1:
        raise ValueError("invalid station limit")
    reasons = []
    if service_route["status"] != "ROUTE_KNOWN":
        reasons.append(service_route["status"])
    if trip_time["state"] != "RESOLVED":
        reasons.append(trip_time["state"])
    if not station_candidates or len(station_candidates) > max_stations:
        reasons.append("STAKEHOLDER_STATION_UNRESOLVED")
    known_garages = sorted({entry["garage"] for entry in station_candidates})
    outcome = {
        "decision": "REQUEST_TRIP_DETAILS" if reasons else "SEND_LOST_PROPERTY_TICKET",
        "stations": [entry["code"] for entry in station_candidates],
        "facilities": known_garages,
        "dispatch_date": trip_time.get("operating_day"),
        "route": service_route["line"],
        "reasons": reasons,
    }
    outcome["handoff"] = handoff(request, outcome)
    return outcome


def review(request: LostTicket, output: dict) -> dict:
    if not (
        output["decision"] != "SEND_LOST_PROPERTY_TICKET"
        or (output["dispatch_date"] is not None and bool(output["stations"]))
    ):
        raise ValueError("lost_ticket" + " 结果无法与业务输入对账")
    result = {
        "contactable_terminals": len(output["facilities"]),
        "referenced_platforms": len(output["stations"]),
        "traveler_followups": len(output["reasons"]),
    }
    return result
