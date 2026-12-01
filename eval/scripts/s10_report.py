"""S10 - Measure cost and latency per task, and test the fallback model.

  python eval/scripts/s10_report.py --run   # 7 tasks + 2 tasks with the primary model broken
  python eval/scripts/s10_report.py         # report only, from the log
"""
import argparse, json, math, statistics, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "eval" / "results" / "s10_production"
LOG = OUT / "requests_log.jsonl"
TASKS = ["t01", "t02", "t07", "t09", "t14", "t16", "t18"]
FALLBACK_TASKS = ["t01", "t07"]


def jl(p):
    p = Path(p)
    return [json.loads(l) for l in p.read_text(encoding="utf-8-sig").splitlines() if l.strip()] if p.exists() else []


def run(pause):
    from app import agent_service as svc
    cases = {c["id"]: c for c in jl(ROOT / "eval" / "agent_testset.jsonl")}
    plan = [(i, False) for i in TASKS] + [(i, True) for i in FALLBACK_TASKS]
    for n, (cid, broken) in enumerate(plan, 1):
        svc.BREAK_PRIMARY = broken
        r = svc.ask(cases[cid]["request"], approve_writes=False, tag=cid + (" primary-broken" if broken else ""))
        svc.BREAK_PRIMARY = False
        print(f"[{n}/{len(plan)}] {cid}{' PRIMARY BROKEN' if broken else ''} -> {r.get('provider')} "
              f"{r.get('model')} | {r.get('seconds')} s | {r.get('tokens')} tokens | {r.get('cost_usd')} $ | "
              f"errors={r.get('errors')}")
        print("   answer:", str(r.get("answer", ""))[:150].replace("\n", " "))
        if n < len(plan):
            time.sleep(pause)


def pct(v, q):
    v = sorted(v)
    return v[max(0, math.ceil(q * len(v)) - 1)] if v else 0


def report(users, per_day):
    rows = jl(LOG)
    if not rows:
        print("No requests logged yet.")
        return
    ok = [r for r in rows if not r.get("error")]
    base = [r for r in ok if not r.get("simulated_primary_failure")]
    fb = [r for r in rows if r.get("simulated_primary_failure")]
    cost = statistics.median([r["cost_usd"] for r in base]) if base else 0
    L = ["# S10 · Cost, latency and fallback", "",
         f"{len(rows)} requests logged · error rate {sum(bool(r.get('error')) for r in rows) / len(rows):.0%} · "
         f"fallback rate {sum(r.get('provider') == 'fallback' for r in rows) / len(rows):.0%}", "",
         "## Per task (normal runs, primary model)", "",
         f"- Latency p50 **{statistics.median([r['seconds'] for r in base]) if base else 0:.1f} s** · "
         f"p95 **{pct([r['seconds'] for r in base], 0.95):.1f} s**",
         f"- Tokens median **{statistics.median([r['tokens'] for r in base]) if base else 0:.0f}** · "
         f"model calls median {statistics.median([r.get('llm_calls') or 0 for r in base]) if base else 0}",
         f"- Cost median **{cost:.5f} $ per task** · {users} users × {per_day} tasks × 30 days ≈ "
         f"**{cost * users * per_day * 30:,.0f} $ per month**", "",
         "## Fallback test (primary model broken on purpose)", "",
         "| Task | Provider used | Model | Answered | Seconds | Errors before success |", "|---|---|---|---|---:|---|"]
    for r in fb:
        L.append(f"| {r['tag']} | {r.get('provider')} | {r.get('model')} | {'✅' if not r.get('error') else '❌'} | "
                 f"{r['seconds']} | {', '.join(r.get('errors') or [])} |")
    L += ["", "## All requests", "", "| Time | Task | Provider | Model | Tools | Tokens | Cost ($) | Seconds | Error |",
          "|---|---|---|---|---|---:|---:|---:|---|"]
    for r in rows:
        L.append(f"| {r['time']} | {r.get('tag')} | {r.get('provider')} | {r.get('model')} | "
                 f"{' > '.join(r.get('tools') or [])} | {r.get('tokens', 0)} | {r.get('cost_usd', 0)} | "
                 f"{r['seconds']} | {r.get('error') or ''} |")
    (OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--pause", type=float, default=10)
    ap.add_argument("--users", type=int, default=1000)
    ap.add_argument("--per-day", type=int, default=5)
    a = ap.parse_args()
    if a.run:
        run(a.pause)
    report(a.users, a.per_day)
