from .contracts import StationAlias
import unicodedata as ud


def calculate(request: StationAlias) -> dict:
    rider_text = request.rider_text
    service_route = request.service_route
    stops = request.stops
    matching = {}
    for stop in stops:
        if stop["line"] != service_route["line"]:
            continue
        direction = service_route["direction"]
        if direction and stop["direction"] != direction:
            continue
        alias = ud.normalize("NFKC", stop["alias"]).upper().strip()
        if alias and alias in rider_text:
            recorded = matching.get(stop["code"])
            if not recorded or len(alias) > recorded[0]:
                matching[stop["code"]] = (len(alias), stop)
    longest = max((part[0] for part in matching.values()), default=0)
    eligible = [
        entry
        for size, entry in sorted(matching.values(), key=lambda pair: pair[1]["code"])
        if size == longest
    ]
    qualified_directions = {entry["direction"] for entry in eligible}
    transfer_points = {}
    for candidate in eligible:
        terminal = candidate["garage"]
        depot_routes = transfer_points.setdefault(terminal, [])
        depot_routes.append(candidate["code"])
    return {
        "station_candidates": eligible,
        "eligible_directions": sorted(qualified_directions),
        "candidate_platforms_by_garage": transfer_points,
    }


def review(request: StationAlias, output: dict) -> dict:
    if not (
        len(output["station_candidates"])
        == len({row["code"] for row in output["station_candidates"]})
    ):
        raise ValueError("station_alias" + " 结果无法与业务输入对账")
    result = {
        "matching_station_codes": len(output["station_candidates"]),
        "associated_garages": len({row["garage"] for row in output["station_candidates"]}),
        "timetable_station_rows": len(request.stops),
    }
    return result
