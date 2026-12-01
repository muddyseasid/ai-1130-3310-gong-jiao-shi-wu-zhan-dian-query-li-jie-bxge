from .contracts import RiderNote
import re
import unicodedata as ud


def calculate(request: RiderNote) -> dict:
    message = request.message
    units = []
    anchors = []
    for index, char in enumerate(message):
        if ud.category(char) == "Cf":
            continue
        expanded = ud.normalize("NFKC", char).upper()
        units.extend(expanded)
        anchors.extend([index] * len(expanded))
    text = "".join(units)
    clocks = []
    for match in re.finditer(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", text):
        hours, minutes = map(int, match.groups())
        if hours >= 24 or minutes >= 60:
            continue
        clocks.append(
            {
                "minute": hours * 60 + minutes,
                "span": [anchors[match.start()], anchors[match.end() - 1] + 1],
            }
        )
    return {"rider_text": text, "clock_spans": clocks}


def review(request: RiderNote, output: dict) -> dict:
    if not (
        all(
            0 <= row["span"][0] < row["span"][1] <= len(request.message)
            for row in output["clock_spans"]
        )
    ):
        raise ValueError("rider_note" + " 结果无法与业务输入对账")
    result = {
        "source_note_characters": len(request.message),
        "interpreted_clock_tokens": len(output["clock_spans"]),
        "distinct_note_clocks": len({entry["minute"] for entry in output["clock_spans"]}),
    }
    aliases = {request.message[row["span"][0] : row["span"][1]] for row in output["clock_spans"]}
    canonical = {row["minute"] for row in output["clock_spans"]}
    result["time_strings_for_dispatch"] = sorted(aliases)
    result["last_local_incident_minute"] = max(canonical, default=None)
    result["has_conflicting_clocks"] = len(canonical) > 1
    return result
