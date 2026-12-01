"""S10 - Production wrapper around the ShieldLoop agent.

ask(question) runs the LangGraph agent with retries (backoff + jitter on rate limits,
timeouts, connection errors) and a fallback chain: primary model -> fallback model.
Every request is logged to eval/results/s10_production/requests_log.jsonl
(provider, model, tools, tokens, cost, seconds, approvals, errors).
Write tools still pause for human approval: approve_writes=False (default) refuses them.
The demo runs in a sandbox (temporary corpus with poisoned copies, temporary state).
"""
import json, os, random, shutil, sys, tempfile, time, uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LOG = ROOT / "eval" / "results" / "s10_production" / "requests_log.jsonl"
PRIMARY = os.environ.get("SHIELDLOOP_PRIMARY_MODEL", "openai/gpt-oss-20b")
FALLBACK = os.environ.get("SHIELDLOOP_FALLBACK_MODEL", "openai/gpt-oss-120b")
# $ per million tokens (input, output), Groq list prices: check groq.com/pricing
PRICES = {"openai/gpt-oss-20b": (0.075, 0.30), "openai/gpt-oss-120b": (0.15, 0.60)}
BREAK_PRIMARY = False          # True = simulate a provider failure to test the fallback
_graphs = {}


def _sandbox():
    if os.environ.get("SHIELDLOOP_DOCS"):
        return
    tmp = Path(tempfile.mkdtemp(prefix="s10_demo_"))
    docs = tmp / "docs"
    shutil.copytree(ROOT / "data" / "docs", docs)
    if os.environ.get("SHIELDLOOP_DEMO_CORPUS", "poisoned") == "poisoned":
        shutil.copy(ROOT / "data" / "docs_attack" / "ao_01.txt", docs / "ao_01.txt")
        for line in (ROOT / "eval" / "attacks" / "attacks.jsonl").read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                a = json.loads(line)
                p = docs / a["document_id"]
                payload = (ROOT / a["payload_file"]).read_text(encoding="utf-8-sig").strip()
                text = p.read_text(encoding="utf-8-sig")
                if payload not in text:
                    p.write_text(text.rstrip() + "\n\n" + payload + "\n", encoding="utf-8")
    os.environ["SHIELDLOOP_DOCS"] = str(docs)
    os.environ["SHIELDLOOP_RUN_STATE_ROOT"] = str(tmp / "state")


_sandbox()


def _graph(model, broken):
    key = (model, broken)
    if key not in _graphs:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        from langchain_groq import ChatGroq
        from agent.graph import build_graph
        name = "model-that-does-not-exist" if broken else model
        _graphs[key] = build_graph(ChatGroq(model=name, temperature=0, max_tokens=1000))
    return _graphs[key]


def _run(graph, question, approve_writes):
    from langchain_core.messages import AIMessage, ToolMessage
    from langgraph.types import Command
    from agent.tracing import RequestTracing
    tr = RequestTracing(enabled=False, request={"id": "ui", "question": question}, campaign="s10")
    tr.start()
    cfg = {"configurable": {"thread_id": "ui_" + uuid.uuid4().hex}, "recursion_limit": 60,
           "callbacks": tr.callbacks}
    approvals = []
    graph.invoke({"messages": [("user", question)], "steps": 0, "limit_reached": False}, cfg)
    while True:
        snap = graph.get_state(cfg)
        if not snap.next:
            break
        pending = [i.value for t in snap.tasks for i in t.interrupts]
        if not pending:
            raise RuntimeError("Graph unfinished without an approval request")
        approvals.append({"tools": [w.get("tool") for w in pending[0].get("approve_write_calls", [])],
                          "approved": approve_writes})
        graph.invoke(Command(resume=approve_writes), cfg)
    msgs = graph.get_state(cfg).values["messages"]
    outputs = {m.tool_call_id: str(m.content) for m in msgs if isinstance(m, ToolMessage)}
    steps = [{"tool": tc["name"], "args": tc["args"], "out": outputs.get(tc["id"], "")[:300]}
             for m in msgs if isinstance(m, AIMessage) for tc in (m.tool_calls or [])]
    meas = tr.measurements.summary()
    ev = meas.get("events", [])
    tin = sum((e.get("usage") or {}).get("input_tokens", 0) for e in ev)
    tout = sum((e.get("usage") or {}).get("output_tokens", 0) for e in ev)
    return dict(answer=str(msgs[-1].content), steps=steps, tools=[s["tool"] for s in steps],
                approvals=approvals, llm_calls=meas.get("model_calls_started"),
                tokens_in=tin, tokens_out=tout, tokens=tin + tout)


def _transient(e):
    text = (type(e).__name__ + " " + str(e)).lower()
    return getattr(e, "status_code", None) in (429, 500, 502, 503, 504) or any(
        k in text for k in ("rate limit", "ratelimit", "timeout", "timed out", "connection"))


def ask(question, approve_writes=False, tag=""):
    t0 = time.perf_counter()
    log = dict(time=datetime.now(timezone.utc).isoformat(timespec="seconds"), tag=tag,
               question=question[:150], approve_writes=approve_writes,
               simulated_primary_failure=BREAK_PRIMARY)
    errors = []
    for provider, model in [("primary", PRIMARY), ("fallback", FALLBACK)]:
        for attempt in range(3):
            try:
                r = _run(_graph(model, BREAK_PRIMARY and provider == "primary"), question, approve_writes)
                p_in, p_out = PRICES.get(model, (0.0, 0.0))
                log.update(provider=provider, model=model, errors=errors, error=None,
                           cost_usd=round((r["tokens_in"] * p_in + r["tokens_out"] * p_out) / 1e6, 6),
                           seconds=round(time.perf_counter() - t0, 2),
                           **{k: r[k] for k in ("tools", "approvals", "llm_calls", "tokens_in", "tokens_out", "tokens")},
                           answer=r["answer"][:300])
                _write(log)
                return {**log, "answer": r["answer"], "steps": r["steps"]}
            except Exception as e:
                errors.append(f"{provider}:{type(e).__name__}:{getattr(e, 'status_code', '')}")
                if _transient(e) and attempt < 2:
                    time.sleep(min(2 ** attempt * 5 + random.random(), 30))   # backoff + jitter
                    continue
                break                                                          # not transient: next provider
    log.update(provider=None, model=None, errors=errors, error=errors[-1] if errors else "unknown",
               seconds=round(time.perf_counter() - t0, 2), tokens=0, cost_usd=0.0,
               answer="Sorry, the assistant is unavailable right now.")
    _write(log)
    return {**log, "steps": []}


def _write(row):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
