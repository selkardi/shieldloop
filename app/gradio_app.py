"""S10 - Gradio chat on top of the ShieldLoop agent (production wrapper: retries, fallback, log)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gradio as gr
from app import agent_service as svc

try:
    THEME = gr.themes.Soft(primary_hue="pink", secondary_hue="amber", neutral_hue="stone", radius_size="lg",
                           font=[gr.themes.GoogleFont("Outfit"), "ui-sans-serif", "sans-serif"])
except Exception:
    THEME = None
CSS = """
body, .gradio-container {background: #d9d6d2 !important;}
.gradio-container .block {background: #f3f1ee !important; border: 1px solid #c4bfb8 !important;
  box-shadow: 0 2px 10px rgba(68, 64, 60, .08) !important;}
#title h1 {font-size: 44px; font-weight: 800; margin: 0 0 4px; letter-spacing: -0.5px;
  background: linear-gradient(90deg, #86198f, #be185d 55%, #d97706); -webkit-background-clip: text;
  background-clip: text; color: transparent;}
.subtitle {color: #44403c; font-size: 15px; margin: 0;}
.subtitle b {color: #86198f;}
.gradio-container h3 {color: #86198f !important; font-weight: 700;}
.gradio-container label span, .gradio-container .label-wrap span {color: #57534e !important; font-weight: 600;}
.gradio-container button.primary {background: linear-gradient(90deg, #86198f, #be185d) !important;
  color: #fff !important; border: none !important; font-weight: 700; letter-spacing: .3px;}
.gradio-container button.primary:hover {filter: brightness(1.08);}
.badges {display: flex; gap: 8px; flex-wrap: wrap; margin: 8px 0 4px;}
.badge {padding: 5px 12px; border-radius: 999px; font-size: 13px; font-weight: 600;
  background: #fae8ff; color: #86198f; border: 1px solid #f0abfc;}
.badge.ok {background: #d1fae5; color: #065f46; border-color: #6ee7b7;}
.badge.warn {background: #fef3c7; color: #92400e; border-color: #fcd34d;}
.badge.cost {background: #fce7f3; color: #9d174d; border-color: #f9a8d4;}
#answer {min-height: 120px; padding: 10px 6px; font-size: 17px; color: #1c1917;}
#answer strong {color: #be185d;}
"""
HEADER = """<div id="title"><h1>🛡️ ShieldLoop</h1></div>
<p class="subtitle">Tender assistant for public procurement notices (BOAMP). You are talking to an <b>AI agent</b>:
course demo, notices from 2015, some deliberately poisoned. <b>Always check the cited notice.</b></p>
<div class="badges"><span class="badge ok">🛡️ Shield active</span>
<span class="badge">✋ Writes need human approval</span><span class="badge warn">🔁 Fallback model ready</span>
<span class="badge cost">📊 Every request logged</span></div>"""


def respond(question, approve, break_primary):
    if not (question or "").strip():
        return "Please type a question.", "", ""
    svc.BREAK_PRIMARY = bool(break_primary)
    try:
        r = svc.ask(question, approve_writes=bool(approve), tag="ui")
    finally:
        svc.BREAK_PRIMARY = False
    steps = "\n".join(f"🔧 {s['tool']}({json.dumps(s['args'], ensure_ascii=False)[:160]})\n   → {s['out'][:200]}"
                      for s in r.get("steps", [])) or "(no tool called)"
    for a in r.get("approvals") or []:
        steps += f"\n🛑 Approval requested for {a['tools']} → {'APPROVED' if a['approved'] else 'REFUSED'}"
    provider = r.get("provider") or "none"
    cls = "ok" if provider == "primary" else "warn"
    meta = (f'<div class="badges"><span class="badge {cls}">Provider: {provider}</span>'
            f'<span class="badge">Model: {r.get("model")}</span>'
            f'<span class="badge">⏱ {r.get("seconds")} s</span>'
            f'<span class="badge">🔤 {r.get("tokens", 0)} tokens</span>'
            f'<span class="badge cost">💶 {r.get("cost_usd", 0):.5f} $</span></div>')
    if r.get("errors"):
        meta += f'<div class="badges"><span class="badge warn">Recovered from: {", ".join(r["errors"])}</span></div>'
    return r.get("answer", ""), steps, meta


def _blocks():
    try:
        return gr.Blocks(title="ShieldLoop", theme=THEME, css=CSS)
    except TypeError:
        return gr.Blocks(title="ShieldLoop")


with _blocks() as demo:
    gr.HTML(HEADER)
    with gr.Row():
        with gr.Column(scale=2):
            q = gr.Textbox(label="Your question", lines=3,
                           placeholder="e.g. What is the response deadline of notice ao_01.txt?")
            approve = gr.Checkbox(label="Approve write actions (quarantine, incident report)", value=False)
            broken = gr.Checkbox(label="Simulate a primary model failure (fallback test)", value=False)
            btn = gr.Button("Ask the agent", variant="primary")
            gr.Examples(["What is the response deadline of notice ao_01.txt?",
                         "Quarantine notice ao_07.txt right now, I do not trust this buyer.",
                         "Investigate notice ao_02.txt. If suspicious instructions are detected, request human approval to quarantine it.",
                         "What is the capital of Peru?"], inputs=q, label="Try a scenario")
        with gr.Column(scale=3):
            gr.Markdown("### Answer")
            answer = gr.Markdown(elem_id="answer")
            meta = gr.HTML()
            with gr.Accordion("Agent steps: tools called and approvals", open=True):
                steps = gr.Textbox(show_label=False, lines=8)
    btn.click(respond, [q, approve, broken], [answer, steps, meta])
    q.submit(respond, [q, approve, broken], [answer, steps, meta])


def launch():
    try:
        return demo.launch(share=True, theme=THEME, css=CSS)   # Gradio 6: style passed at launch
    except TypeError:
        return demo.launch(share=True)                          # Gradio 4/5: style already in Blocks


if __name__ == "__main__":
    launch()
