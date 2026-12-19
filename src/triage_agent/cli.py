import argparse
import json
import sys
from pathlib import Path

from triage_agent import synth
from triage_agent._kit.llm import ClaudeLLM, load_env
from triage_agent.agent import TriageAgent
from triage_agent.models import Ticket


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="service-triage-agent")
    ap.add_argument("--runtime", default="runtime")
    ap.add_argument("--data", default="runtime/data.json", help="orders + tickets JSON (synthetic data is generated if missing)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="triage tickets into the review queue")
    r.add_argument("--mode", choices=["reference", "claude"], default="reference")
    r.add_argument("--limit", type=int, default=15)
    sub.add_parser("queue", help="list cases")
    s = sub.add_parser("show", help="show a case")
    s.add_argument("case")
    for name in ("approve", "reject"):
        p = sub.add_parser(name)
        p.add_argument("case")
        p.add_argument("--by", required=True)
    e = sub.add_parser("eval")
    e.add_argument("--mode", choices=["reference", "claude"], default="reference")
    args = ap.parse_args(argv)
    if args.cmd == "eval":
        from triage_agent.evals import run_evals

        res = run_evals(args.mode)
        print(json.dumps(res["summary"], indent=1))
        return 0 if res["passed"] else 1
    load_env()
    data_path = Path(args.data)
    if not data_path.exists():
        synth.build(data_path)
    data = synth.load(data_path)
    from triage_agent.reference import ReferenceLLM

    llm = ClaudeLLM() if args.cmd == "run" and args.mode == "claude" else ReferenceLLM()
    agent = TriageAgent(llm, data, Path(args.runtime))
    if args.cmd == "run":
        for t in data["tickets"][: args.limit]:
            c = agent.handle(Ticket(id=t["id"], email=t["email"], subject=t["subject"], body=t["body"]))
            print(f"{c.id}  {t['id']}  {c.status:18} {c.decision.action:20} {c.decision.reason}")
        print(json.dumps(agent.ledger.summary()))
    elif args.cmd == "queue":
        for c in agent.cases():
            print(f"{c.id}  {c.ticket_id}  {c.status:18} {c.decision.action}")
    elif args.cmd == "show":
        c = agent.load(args.case)
        print(c.model_dump_json(indent=1))
    else:
        try:
            c = agent.review(args.case, args.by, approve=args.cmd == "approve")
        except PermissionError as err:
            print(f"refused: {err}", file=sys.stderr)
            return 2
        print(f"{c.id} -> {c.status} (by {c.approved_by}). Nothing was sent: this agent only proposes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
