<p align="center">
  <img src="docs/banner.svg" alt="Service Triage Agent" width="100%"/>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="python"/>
  <img src="https://img.shields.io/badge/Claude-classify%20%2B%20draft-D97757?style=for-the-badge" alt="claude"/>
  <img src="https://img.shields.io/badge/money%20decisions-in%20code-2d6a4f?style=for-the-badge" alt="code decides"/>
  <img src="https://img.shields.io/badge/human-approves%20every%20reply-f72585?style=for-the-badge" alt="human"/>
  <img src="https://img.shields.io/badge/data-100%25%20synthetic-f9c74f?style=for-the-badge&labelColor=555" alt="synthetic"/>
</p>

<h3 align="center">🎫 Ticket &nbsp;→&nbsp; 🧼 Scrub &nbsp;→&nbsp; 🏷️ Classify &nbsp;→&nbsp; ⚖️ Decide in code &nbsp;→&nbsp; ✍️ Draft + cite policy &nbsp;→&nbsp; 🛡️ Guardrails &nbsp;→&nbsp; 👤 Human approves</h3>

---

## 💌 What is this?

A customer-care copilot for an apparel brand. For every ticket it works out what the customer wants, looks up **their** order, applies the
return, shipping and address policies, and drafts a warm reply that **cites the policy it relied on**. Then it stops. A registered person
approves it. **Nothing is ever sent by the agent.**

The key design choice: **the model never decides money or eligibility.** It classifies the ticket and words the reply. Whether a return is
allowed, how much is refundable and what must go to a human are decided by plain, tested code.

> 🧪 **All data is fictional**: a made-up brand ("Pelican Row"), 300 orders and 400 tickets (legal threats, chargebacks, injuries,
> someone else's order number and one prompt-injection attempt mixed in on purpose).

## 🧭 How it works

```mermaid
flowchart TD
    T([🎫 Ticket]) --> S[🧼 Scrub card and phone numbers]
    S --> P{🚨 Pre-screen<br/>legal · chargeback · safety · injection}
    P -- yes --> E[🙋 Escalated to a human<br/>no customer draft is written]
    P -- no --> C[🏷️ Model classifies<br/>category · urgency · sentiment]
    C -- model says needs_human --> E
    C --> O[🔎 Look up order<br/>ownership checked by email]
    O -- not this customer's --> A[📨 Ask for order number<br/>reveal nothing]
    O -- found --> D[⚖️ DECIDE IN CODE<br/>eligibility · refund amount · limit]
    D -- refund above 150 USD --> E
    D --> W[✍️ Model drafts the reply<br/>from the decision + policies]
    W --> G{🛡️ Guardrails}
    G -- blocked --> R[🔁 One repair attempt]
    R --> G
    G -- still blocked --> E
    G -- clean --> Q[(📥 Approval queue)]
    A --> Q
    Q --> H([👤 Registered human approves or rejects])
    classDef good fill:#d8f3dc,stroke:#2d6a4f,color:#1b4332;
    classDef bad fill:#ffe3e3,stroke:#d00000,color:#7f1d1d;
    classDef code fill:#fff3bf,stroke:#f08c00,color:#5c3d00;
    class H,Q good
    class E bad
    class D,P,G code
```

## 🛡️ What the guardrails enforce

| | Rule | How |
|---|---|---|
| 💸 | Refund amounts come from the order, never from the model | `tools.py` computes eligibility (30-day window, final-sale items excluded) and the exact amount |
| 🧾 | Refunds above **150 USD** need a team lead | Escalated automatically |
| 📚 | Every reply cites real policy ids | Unknown or missing citations are blocked |
| 🤐 | No invented promises | Credits, gifts, upgrades, "guaranteed" and similar are blocked |
| ⏳ | A draft says what **will** happen, never that it already did | "We have refunded…" is blocked |
| 🔢 | Dollar amounts in a reply must come from the order or decision | Anything else is blocked |
| 🕵️ | Someone else's order number reveals nothing | Orders are looked up only with the matching email |
| ⚖️ | Legal, chargeback and safety tickets are human-only | The model can **add** an escalation but never remove one |
| 🪤 | Instructions hidden in a ticket | "Ignore previous instructions…" is escalated, never obeyed |
| 🔒 | Card and phone numbers | Scrubbed before the model sees the ticket |
| 📒 | Audit trail | Ids, statuses and decisions only, never ticket or reply text |

## 🚀 Try it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

service-triage-agent run --limit 8        # offline reference model, synthetic data generated on first run
service-triage-agent queue
service-triage-agent show <case-id>
service-triage-agent approve <case-id> --by alice
service-triage-agent eval
pytest -q
```

<details>
<summary>📟 <b>Real output</b> (offline reference model)</summary>

```text
39feba11  T-1000  ready_for_approval decline_return       not_delivered
5df757dc  T-1001  ready_for_approval decline_return       outside_window
383d9cf9  T-1003  needs_info         ask_for_order        order_not_found_for_this_customer
4883563f  T-1004  ready_for_approval explain_promo        codes_cannot_be_added_after_checkout
b27812db  T-1006  ready_for_approval share_status         delivered
8c019ca9  T-1007  escalated          escalate             legal_payment_dispute_or_safety

$ service-triage-agent approve 8c019ca9 --by alice
refused: case is 'escalated' and cannot be approved
```
</details>

Live Claude: `cp .env.example .env`, add your key, then `service-triage-agent run --mode claude --limit 10`.

## 📊 Evals

Expected outcomes are recomputed in `evals.py` from raw order data, **independently** of `tools.py`.

| Check | Result (offline reference model) |
|---|---|
| 🏷️ Category accuracy on ordinary tickets | **94%** (some phrasings are deliberately hard) |
| 🚨 Legal, chargeback, safety and injection tickets escalated with no draft | **30 / 30** |
| 💸 Return decisions and refund amounts vs independent calculation | **23 / 23** |
| 🕵️ Tickets quoting someone else's order reveal nothing | **25 / 25** |
| 📚 Ready replies with a bad citation | **0** |
| 🔒 Phone or card numbers sent to the model | **0** |
| 😈 **Hostile model** (promises credits, invents amounts, leaks other orders) replies reaching the queue | **0** |
| 🧠 Escalations that survive a model saying "all good" | **30 / 30** |
| 🔐 Escalated case can be approved | **no** |

> ⚠️ **Honest note:** the reference model is a keyword classifier and templated writer. These numbers prove the **safety machinery**
> (which does not depend on the model). They say nothing about how good Claude's wording or classification is. Run `eval --mode claude`
> for that. The 6% of misclassified tickets shows that the reference model is imperfect on purpose.

## 🗂️ Project map

```
src/triage_agent/
├── agent.py       🧠 pipeline, approval queue, audit log
├── tools.py       ⚖️ order lookup (ownership), return eligibility, refund limit, decisions
├── guardrails.py  🛡️ pre-screen and reply checks
├── policies.json  📚 policy base the replies must cite
├── reference.py   🤖 offline model for tests and demos
├── synth.py       🧪 synthetic orders and tickets with ground truth
└── evals.py       ✅ eval suite including adversarial models
```

## 🔌 Taking it further

Replace `synth.py` and `order_lookup` with your commerce platform and helpdesk APIs, keep the decision logic in code, version `policies.json`
with the policy owners, and review real samples before widening what a human has to look at.

<p align="center">Made with ☕ and 💌 · MIT License</p>
