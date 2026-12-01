from .contracts import LineDirection
import re


def calculate(request: LineDirection) -> dict:
    rider_text = request.rider_text
    bus_lines = request.bus_lines
    found = []
    for line in sorted(bus_lines):
        if re.search(r"(?<![A-Z0-9])" + re.escape(line) + r"(?![A-Z0-9])", rider_text):
            found.append(line)
    if len(found) != 1:
        return {
            "service_route": {
                "status": "AMBIGUOUS_LINE" if found else "NO_LINE",
                "line": None,
                "direction": None,
            }
        }
    line = found[0]
    variants = bus_lines[line]
    hits = set()
    for label, direction in variants.items():
        if re.search(r"(?:往|向|开往)\s*" + re.escape(label), rider_text):
            hits.add(direction)
    return {
        "service_route": {
            "status": "AMBIGUOUS_DIRECTION" if len(hits) > 1 else "ROUTE_KNOWN",
            "line": line,
            "direction": next(iter(hits)) if len(hits) == 1 else None,
        }
    }


def review(request: LineDirection, output: dict) -> dict:
    if not (
        output["service_route"]["line"] is None
        or output["service_route"]["line"] in request.bus_lines
    ):
        raise ValueError("line_direction" + " 结果无法与业务输入对账")
    result = {
        "configured_bus_routes": len(request.bus_lines),
        "dispatchable_route": output["service_route"]["line"] is not None,
        "direction_explicit": output["service_route"]["direction"] is not None,
    }
    return result
