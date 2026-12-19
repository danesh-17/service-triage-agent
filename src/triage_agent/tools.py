"""Deterministic business tools. The model never decides money or eligibility: these functions do."""

from datetime import date

from triage_agent.models import Decision

RETURN_DAYS = 30
LATE_AFTER_DAYS = 12
REFUND_LIMIT_USD = 150.0


def order_lookup(orders: dict, order_id: str | None, email: str) -> dict | None:
    """Returns the order only if it belongs to this customer. Anything else looks the same as 'not found'."""
    o = orders.get(order_id or "")
    return o if o and o["email"].lower() == email.lower() else None


def _days(since: str | None, today: date) -> int | None:
    return (today - date.fromisoformat(since)).days if since else None


def return_check(order: dict, today: date) -> dict:
    if order["status"] != "delivered":
        return {"eligible": False, "reason": "not_delivered", "refund": 0.0}
    age = _days(order["delivered"], today)
    refundable = [i for i in order["items"] if not i["final_sale"]]
    if age > RETURN_DAYS:
        return {"eligible": False, "reason": "outside_window", "refund": 0.0, "days_since_delivery": age}
    if not refundable:
        return {"eligible": False, "reason": "all_final_sale", "refund": 0.0, "days_since_delivery": age}
    return {"eligible": True, "reason": "ok", "refund": round(sum(i["price"] for i in refundable), 2), "days_since_delivery": age,
            "final_sale_excluded": len(order["items"]) - len(refundable)}


def decide(category: str, order: dict | None, today: date, escalate_reason: str | None = None) -> Decision:
    if escalate_reason:
        return Decision(action="escalate", reason=escalate_reason, policy_ids=["P-ESC"])
    if category in ("product_question", "other"):
        return Decision(action="none", reason="no_order_needed")
    if category not in ("order_status", "return_request", "exchange", "damaged_item", "refund_status", "promo_issue", "address_change"):
        return Decision(action="none")
    if order is None:
        return Decision(action="ask_for_order", reason="order_not_found_for_this_customer")
    if category == "order_status":
        age = _days(order["placed"], today)
        if order["status"] != "delivered" and age >= LATE_AFTER_DAYS:
            return Decision(action="open_carrier_trace", reason=f"{age}_days_since_order", policy_ids=["P-SHIP"])
        return Decision(action="share_status", reason=order["status"], policy_ids=["P-SHIP"])
    if category == "return_request":
        r = return_check(order, today)
        if not r["eligible"]:
            ids = ["P-RET-30"] + (["P-FINAL"] if r["reason"] == "all_final_sale" else [])
            return Decision(action="decline_return", reason=r["reason"], policy_ids=ids)
        if r["refund"] > REFUND_LIMIT_USD:
            return Decision(action="escalate", refund_usd=r["refund"], reason="refund_above_limit", policy_ids=["P-RET-30", "P-LIMIT"])
        ids = ["P-RET-30", "P-REFTIME"] + (["P-FINAL"] if r.get("final_sale_excluded") else [])
        return Decision(action="send_return_label", refund_usd=r["refund"], reason="eligible", policy_ids=ids)
    if category == "refund_status":
        return Decision(action="share_status", reason="refund_timing", policy_ids=["P-REFTIME"])
    if category == "exchange":
        r = return_check(order, today)
        if r["eligible"]:
            return Decision(action="start_exchange", reason="eligible", policy_ids=["P-EXCH"] + (["P-FINAL"] if r.get("final_sale_excluded") else []))
        return Decision(action="decline_return", reason=r["reason"], policy_ids=["P-EXCH"])
    if category == "damaged_item":
        if order["status"] != "delivered":
            return Decision(action="share_status", reason="not_delivered", policy_ids=["P-SHIP"])
        if order["total"] > REFUND_LIMIT_USD:
            return Decision(action="escalate", refund_usd=order["total"], reason="refund_above_limit", policy_ids=["P-DMG", "P-LIMIT"])
        return Decision(action="replace_or_refund", refund_usd=order["total"], reason="photo_requested", policy_ids=["P-DMG"])
    if category == "promo_issue":
        return Decision(action="explain_promo", reason="codes_cannot_be_added_after_checkout", policy_ids=["P-PROMO"])
    if category == "address_change":
        if order["status"] == "processing":
            return Decision(action="update_address", reason="still_processing", policy_ids=["P-ADDR"])
        return Decision(action="decline_address", reason="already_shipped", policy_ids=["P-ADDR"])
    return Decision(action="none")
