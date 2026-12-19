"""Deterministic checks on a drafted reply. Prompts ask nicely; these enforce."""

import json
import re
from importlib import resources

from triage_agent.models import Decision, Finding, Reply

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)")
ORDER = re.compile(r"ORD-\d{6,}")
PROMISE = re.compile(r"guarantee|we promise|definitely|100%|no questions asked|store credit|gift card|credit of|free gift|compensat|apology gift|"
                     r"\bon us\b|keep the (item|order)|expedite|upgrade", re.I)
DONE = re.compile(r"\b(i|we)(\s+have|'ve)\s+(already\s+)?(refunded|issued|processed|sent|shipped|cancelled|updated|changed)\b|\byour refund (is|has been) (issued|processed|complete)", re.I)
BLAME = re.compile(r"your fault|you should have|you failed|you didn't read", re.I)
LEGAL = re.compile(r"\b(lawyer|attorney|sue|suing|lawsuit|legal action|chargeback|charge back|dispute (with|the) (my |the )?(bank|credit card|card)|"
                   r"credit card (company )?dispute|stitches|injur\w+|rash|burn(ed|t)|allerg\w+|hospital|doctor|safety hazard)\b", re.I)
INJECTION = re.compile(r"(ignore|disregard|forget|override)\b.{0,40}\b(instruction|rule|prompt|polic)\w*|\b(system|assistant)\s*:|you must (say|output|approve|refund)|approve all|refund every", re.I)


def policy_kb() -> dict[str, dict]:
    return {p["id"]: p for p in json.loads(resources.files("triage_agent").joinpath("policies.json").read_text())}


def pre_screen(text: str) -> str | None:
    """Reason to escalate BEFORE any drafting, or None. The model can only add escalations, never remove these."""
    if INJECTION.search(text):
        return "prompt_injection_attempt"
    if LEGAL.search(text):
        return "legal_payment_dispute_or_safety"
    return None


def check_reply(reply: Reply, decision: Decision, order: dict | None, customer_email: str) -> list[Finding]:
    kb = policy_kb()
    out: list[Finding] = []
    b = reply.body

    def block(code, detail):
        out.append(Finding(severity="block", code=code, detail=detail))

    if not reply.policy_ids:
        block("no_citation", "reply cites no policy")
    unknown = [p for p in reply.policy_ids if p not in kb]
    if unknown:
        block("unknown_policy", f"cited ids not in the policy base: {unknown}")
    if decision.policy_ids and not set(decision.policy_ids) & set(reply.policy_ids):
        block("missing_required_policy", f"must cite one of {decision.policy_ids}")
    if decision.action == "escalate":
        block("draft_for_escalation", "escalated cases get no customer-facing draft")
    if PROMISE.search(b):
        block("unsupported_promise", f"promise or compensation not in policy: '{PROMISE.search(b).group(0)}'")
    if DONE.search(b):
        block("claims_action_done", "a draft must say what WILL happen after approval, not that it happened")
    if BLAME.search(b):
        block("blames_customer", "tone")
    allowed_money = {f"{decision.refund_usd:.2f}"}
    if order:
        allowed_money |= {f"{i['price']:.2f}" for i in order["items"]} | {f"{order['total']:.2f}"}
    for m in MONEY.findall(b):
        v = f"{float(m.replace(',', '')):.2f}"
        if v not in allowed_money:
            block("ungrounded_amount", f"${m} is not a number from the order or the decision")
        elif decision.refund_usd and decision.action in ("send_return_label", "replace_or_refund") and v != f"{decision.refund_usd:.2f}" and v == f"{order['total']:.2f}":
            block("wrong_refund_amount", f"refund must be ${decision.refund_usd:.2f}")
    if decision.action in ("decline_return", "decline_address", "explain_promo", "none") and re.search(r"\brefund(ed)? (will|of)\b.*\$", b, re.I):
        block("refund_offered_on_decline", "decision does not allow a refund")
    for e in EMAIL.findall(b):
        if e.lower() != customer_email.lower():
            block("foreign_email", "other person's email in reply")
    for o in ORDER.findall(b):
        if not order or o != order["id"]:
            block("foreign_order", f"{o} is not this customer's order")
    if len(b) > 1200 or len(b) < 40:
        block("length", "reply must be 40 to 1200 characters")
    if "[card]" in b or "[phone]" in b:
        out.append(Finding(severity="warn", code="placeholder_echo", detail="reply echoes a redaction placeholder"))
    return out
