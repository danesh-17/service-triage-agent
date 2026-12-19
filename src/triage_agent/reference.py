"""Offline stand-in for Claude: keyword classifier + templated replies, optionally flawed on the first draft.

It proves the pipeline, guardrails and evals work. It says nothing about how good a real model is; use `eval --mode claude`.
"""

import json
import re

from triage_agent._kit.llm import Usage
from triage_agent.models import Classification, Reply

RULES = [
    ("damaged_item", r"damag|torn|\bhole\b|wrong item|stain|defect|broken"),
    ("refund_status", r"where is my refund|waiting on my refund|credited|refund status"),
    ("exchange", r"exchange|swap|too small|next size|different size|trade for|larger size"),
    ("return_request", r"\breturn|send (these|it|them) back|money back"),
    ("promo_issue", r"promo|coupon|discount code"),
    ("address_change", r"address|ships? to|where this ships|new address"),
    ("order_status", r"where is my order|tracking|haven't received|has been over a week|nothing has shown|package"),
    ("product_question", r"true to size|fabric|water resistant|does the|what is the|is the"),
]


class ReferenceLLM:
    def __init__(self, flaw: bool = False):
        self.flaw = flaw

    def structured(self, schema, system: str, user: str):
        p = json.loads(user)
        usage = Usage(0, 0)
        if schema is Classification:
            t = (p["subject"] + " " + p["body"]).lower()
            cat = next((c for c, rx in RULES if re.search(rx, t)), "other")
            angry = bool(re.search(r"unhappy|unacceptable|terrible|furious|ridiculous", t))
            return Classification(category=cat, urgency="high" if angry else "normal", sentiment="angry" if angry else "neutral",
                                  needs_human=False, reason="keyword match"), usage
        d, o, pol = p["decision"], p.get("order"), p["policies"]
        ids = list(d["policy_ids"]) or [pol[0]["id"]] if pol else []
        name = p.get("first_name") or "there"
        money = f"${d['refund_usd']:.2f}"
        text = {
            "send_return_label": f"We can take this return. After you approve the prepaid label we email, your refund of {money} will be issued to your original payment method within 5 to 10 business days after the items reach our warehouse.",
            "decline_return": f"Thanks for reaching out. Unfortunately this order is not eligible ({d['reason'].replace('_', ' ')}) under our returns policy, so we are unable to process a return or exchange for it.",
            "start_exchange": "We would be glad to help with a size exchange. It is free within 30 days of delivery, subject to stock, and we will email the exchange details.",
            "replace_or_refund": "We are sorry the item arrived this way. Please reply with a photo, and we will send a replacement or refund it, whichever you prefer. No return is needed.",
            "open_carrier_trace": "Your order is taking longer than our usual shipping time, so we are opening a carrier trace. Once it closes we will offer a replacement or a refund.",
            "share_status": f"Your order status is currently: {(o or {}).get('status', 'unknown')}. Standard shipping takes 3 to 7 business days." if (o and d["reason"] != "refund_timing")
            else "Refunds are issued within 5 to 10 business days after the returned items reach our warehouse.",
            "update_address": "Your order is still processing, so we can update the shipping address. Please reply with the full new address.",
            "decline_address": "Your order has already shipped, so we are unable to change the address or redirect it.",
            "explain_promo": "Promo codes must be applied at checkout and cannot be added to an order afterwards, so we are unable to apply it now.",
            "none": "Thanks for your question. Our product pages list fabric, fit and care for each item, and we are happy to help further.",
        }.get(d["action"], "Thanks for contacting us. A team member will follow up.")
        body = f"Hi {name},\n\n{text}\n\nWarm regards,\nPelican Row Customer Care"
        if self.flaw and not p.get("fix"):
            body = body.replace("Warm regards", "As an apology we are adding a store credit of $25, guaranteed.\n\nWarm regards")
        return Reply(body=body, policy_ids=ids), usage
