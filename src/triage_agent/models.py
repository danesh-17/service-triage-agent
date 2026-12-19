from typing import Literal

from pydantic import BaseModel

Category = Literal["order_status", "return_request", "exchange", "damaged_item", "refund_status", "promo_issue", "address_change",
                   "product_question", "escalation", "other"]


class Ticket(BaseModel):
    id: str
    email: str
    subject: str
    body: str


class Classification(BaseModel):
    category: Category
    urgency: Literal["low", "normal", "high"]
    sentiment: Literal["positive", "neutral", "negative", "angry"]
    needs_human: bool
    reason: str


class Reply(BaseModel):
    body: str
    policy_ids: list[str]


class Finding(BaseModel):
    severity: Literal["block", "warn"]
    code: str
    detail: str


class Decision(BaseModel):
    """What the system (not the model) decided. The model only classifies and words the reply."""
    action: Literal["none", "send_return_label", "decline_return", "start_exchange", "replace_or_refund", "open_carrier_trace",
                    "share_status", "update_address", "decline_address", "explain_promo", "ask_for_order", "escalate"]
    refund_usd: float = 0.0
    reason: str = ""
    policy_ids: list[str] = []


class Case(BaseModel):
    id: str
    status: Literal["ready_for_approval", "needs_info", "escalated", "approved", "rejected"]
    ticket_id: str
    classification: Classification | None = None
    decision: Decision
    draft: str = ""
    cited: list[str] = []
    findings: list[Finding] = []
    repairs: int = 0
    approved_by: str | None = None
    cost: dict = {}
