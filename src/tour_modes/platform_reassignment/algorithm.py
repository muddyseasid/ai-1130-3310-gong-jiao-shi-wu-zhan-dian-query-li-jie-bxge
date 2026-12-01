from .contracts import ReassignmentRequest


def _reconciles_with_note(request: ReassignmentRequest) -> bool:
    """旧单指令须能与原留言对账：每条指令的留言摘录都应出自原留言。"""
    note = request.original_note
    return all(row["rider_note"].strip() and row["rider_note"] in note for row in request.original_dispatches)


def calculate(request: ReassignmentRequest) -> dict:
    index_by_old = {row["old_code"]: row for row in request.platform_index}
    approved_by_old = {row["old_code"]: row for row in request.approved_replacements}

    # 旧单和原留言对账不符，整张改派单不能生效。
    if not _reconciles_with_note(request):
        return {
            "decision": "HOLD_REASSIGNMENT",
            "reasons": ["RECONCILIATION_MISMATCH"],
            "query_platforms": [],
            "suspended_instructions": [],
            "radio_dispatches": [],
            "pending_approvals": [row["platform"] for row in request.original_dispatches],
        }

    query_platforms: list[str] = []
    suspended: list[str] = []
    dispatches: list[dict] = []
    pending: list[str] = []
    needs_approval = False

    for order in request.original_dispatches:
        old_code = order["platform"]
        index_row = index_by_old.get(old_code)

        # 站名改了但仍是原站口：索引未将其停用，车场照旧查，不另派。
        if index_row is None or index_row["active"]:
            query_platforms.append(old_code)
            dispatches.append(
                {
                    "action": "KEEP_QUERYING",
                    "depot": order["depot"],
                    "platform": old_code,
                    "service_day": order["service_day"],
                    "vehicle_line": order["vehicle_line"],
                }
            )
            continue

        # 站口索引已确认停用：旧站口指令失效。
        suspended.append(old_code)
        replacement = approved_by_old.get(old_code)
        if replacement is None:
            # 替代站口尚未核准：先挂起等待，不能猜车场派单。
            needs_approval = True
            pending.append(old_code)
            continue

        # 核准过的替代站口：改派到新站口，沿用原指令的线路与运营日。
        dispatches.append(
            {
                "action": "REASSIGN",
                "depot": replacement["depot"],
                "platform": replacement["platform"],
                "replaces": old_code,
                "service_day": order["service_day"],
                "vehicle_line": order["vehicle_line"],
            }
        )

    # 收车前只核准了部分替代站口：整张改派单冻结，等齐核准再发，避免叫错车场。
    if needs_approval:
        decision = "HOLD_REASSIGNMENT"
        reasons = sorted(set(["REPLACEMENT_PENDING_APPROVAL"]))
    else:
        decision = "ISSUE_REASSIGNMENT"
        reasons = []

    return {
        "decision": decision,
        "reasons": reasons,
        "query_platforms": query_platforms,
        "suspended_instructions": suspended,
        "radio_dispatches": [] if needs_approval else dispatches,
        "pending_approvals": pending,
    }


def review(request: ReassignmentRequest, output: dict) -> dict:
    ordered = [row["platform"] for row in request.original_dispatches]
    accounted = output["query_platforms"] + output["suspended_instructions"]
    if sorted(accounted) != sorted(ordered) or len(accounted) != len(set(accounted)):
        raise ValueError("platform_reassignment" + " 结果无法与旧单逐条对账")
    if output["decision"] == "ISSUE_REASSIGNMENT" and output["pending_approvals"]:
        raise ValueError("platform_reassignment" + " 存在待核准时不得签发改派单")
    if output["decision"] == "ISSUE_REASSIGNMENT" and not output["radio_dispatches"]:
        raise ValueError("platform_reassignment 签发空派单无法指导车场")
    return {
        "legacy_instructions": len(request.original_dispatches),
        "platforms_still_queryable": len(output["query_platforms"]),
        "suspended_instructions": len(output["suspended_instructions"]),
        "approved_replacements": len(request.approved_replacements),
        "radio_dispatches_issued": len(output["radio_dispatches"]),
    }
