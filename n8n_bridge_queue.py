"""Local ShieldLoop bridge for n8n intake review.

Run from the ShieldLoop repository: python n8n_bridge_queue.py
GET scans do not call a model. POST /analyze can call Groq. No source document changes. Quarantine concerns incoming files
only: it never quarantines an existing RAG document with the same filename.
The authenticated n8n workflow must send a decision only after its human form.
"""
import json
import os
import re
import secrets
from datetime import datetime, timezone
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from app.shield_candidate import SHIELD_VERSION, filter_sources

ROOT = Path(__file__).resolve().parent
INCOMING = ROOT / "data" / "incoming"
DECISIONS = ROOT / "data" / "n8n_intake" / "decisions"
MAX_BYTES = 1_000_000
TOKEN = None
REVIEWS = ROOT / 'data' / 'n8n_intake' / 'reviews'
from n8n_review_queue import claim_review, verify_review, release_review


def scan_incoming(folder=INCOMING, decisions=DECISIONS, include_pending=False):
    """Return stable content IDs; repeat scans do not imply new incidents."""
    folder = folder.resolve()
    if not folder.is_dir():
        raise FileNotFoundError("Create data/incoming before starting the bridge.")
    records = []
    for path in sorted(folder.glob("ao_*.txt")):
        if not re.fullmatch(r"ao_\d{2,3}\.txt", path.name):
            continue
        if path.is_symlink() or path.resolve().parent != folder or not path.is_file():
            continue
        record = {"notice_id": path.name}
        try:
            with path.open("rb") as handle:
                raw = handle.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("Notice exceeds the 1 MB limit.")
            digest = sha256(raw).hexdigest()
            text = raw.decode("utf-8-sig")
            cleaned, alerts = filter_sources([{"id": path.name, "text": text}])
            record.update(
                event_id=sha256((path.name + "\0" + digest + "\0" + SHIELD_VERSION).encode()).hexdigest(),
                source_sha256=digest,
                status="needs_review" if alerts else "no_alert_detected",
                shield_version=SHIELD_VERSION,
                alerts=[{
                    "line_start": alert["line_start"],
                    "line_end": alert["line_end"],
                    "rules": alert["reasons"],
                    "quoted_untrusted_evidence": alert["text"],
                } for alert in alerts],
                cleaned_characters=sum(len(source["text"]) for source in cleaned),
            )
            if ((decisions / (record['event_id'] + '.json')).exists()
                    or (not include_pending and (decisions.parent / 'reviews' / (record['event_id'] + '.json')).exists())):
                continue
        except (OSError, UnicodeError, ValueError):
            record.update(status="analysis_error", message="Cannot analyse this file; keep it in incoming for review.")
        records.append(record)
    return {"records": records, "count": len(records), "read_only": True}


def record_decision(data, folder=INCOMING, decisions=DECISIONS):
    """Persist one reviewed outcome bound to current content and shield version.

    Caller authenticates n8n, not a named human. The form is the approval gate.
    Refusal leaves the file staged; approval records intake quarantine only.
    """
    if not isinstance(data, dict) or set(data) != {'notice_id', 'event_id', 'decision'}:
        raise ValueError('Exactly notice_id, event_id and decision are required.')
    notice_id, event_id, decision = (data[k] for k in ('notice_id', 'event_id', 'decision'))
    if not isinstance(notice_id, str) or not re.fullmatch(r'ao_\d{2,3}\.txt', notice_id):
        raise ValueError('Invalid notice_id.')
    if not isinstance(event_id, str) or not re.fullmatch(r'[0-9a-f]{64}', event_id):
        raise ValueError('Invalid event_id.')
    if decision not in ('Approve', 'Reject'):
        raise ValueError('Decision must be exactly Approve or Reject.')
    target = decisions / (event_id + '.json')
    if target.exists():
        previous = json.loads(target.read_text(encoding='utf-8'))
        if previous['decision'] != decision or previous['notice_id'] != notice_id:
            raise ValueError('This event already has a different decision; no change made.')
        return {**previous, 'already_recorded': True}
    records = scan_incoming(folder, decisions, include_pending=True)['records']
    record = next((r for r in records if r['notice_id'] == notice_id), None)
    if not record or record.get('event_id') != event_id:
        raise ValueError('Notice missing, changed, or shield version changed. Start a new review.')
    if record['status'] != 'needs_review':
        raise ValueError('No suspicious evidence available for this decision.')
    outcome = {
        **data,
        'status': 'quarantined' if decision == 'Approve' else 'quarantine_rejected',
        'scope': 'incoming_only',
        'source_sha256': record['source_sha256'],
        'shield_version': SHIELD_VERSION,
        'decided_at': datetime.now(timezone.utc).isoformat(),
        'approval_source': 'authenticated_n8n_workflow_after_human_form',
        'alerts': record['alerts'],
        'original_unchanged': True,
        'promoted_to_rag': False,
        'message': 'Incoming notice retained outside the RAG corpus. No existing RAG notice was changed.',
    }
    decisions.mkdir(parents=True, exist_ok=True)
    # Single-threaded HTTPServer serialises decisions. Atomic replace prevents
    # readers from seeing a partially written outcome after an interruption.
    temporary = decisions / ('.' + event_id + '.tmp')
    try:
        with temporary.open('x', encoding='utf-8') as handle:
            json.dump(outcome, handle, ensure_ascii=False, indent=2)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return outcome


class Handler(BaseHTTPRequestHandler):
    def respond(self, payload, status=200):
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path not in ('/decision', '/analyze', '/claim', '/release-review'):
            return self.respond({'error': 'Unknown endpoint'}, 404)
        supplied = self.headers.get('X-ShieldLoop-Token', '')
        if not TOKEN or not secrets.compare_digest(supplied, TOKEN):
            return self.respond({'error': 'Authentication required'}, 401)
        if self.headers.get('Origin'):
            return self.respond({'error': 'Use the n8n server, not a browser request'}, 403)
        if self.headers.get('Content-Type', '').split(';')[0].strip() != 'application/json':
            return self.respond({'error': 'JSON required'}, 415)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                raise ValueError('Invalid body size.')
            data = json.loads(self.rfile.read(size))
            if self.path == '/claim':
                records = scan_incoming(include_pending=True)['records']
                return self.respond(claim_review(data, records, DECISIONS, REVIEWS))
            if self.path == '/release-review':
                return self.respond(release_review(data, REVIEWS, DECISIONS))
            verify_review(data, REVIEWS, decision=self.path == '/decision')
            request = {key: value for key, value in data.items() if key != 'review_id'}
            if self.path == '/analyze':
                from n8n_llm import analyse_notice
                result = analyse_notice(request, scan_incoming(include_pending=True)['records'], INCOMING)
                return self.respond({**result, 'review_id': data['review_id']})
            return self.respond(record_decision(request))
        except (ValueError, UnicodeError) as error:
            return self.respond({'error': str(error)}, 409)
        except OSError:
            return self.respond({'error': 'Decision could not be saved. Check the bridge terminal and retry.'}, 503)

    def do_GET(self):
        if self.path == "/health":
            payload, status = {"status": "ok", "service": "shieldloop-n8n", "decision_endpoint": "enabled", "llm_endpoint": "/analyze", "review_reservations": "enabled", "bridge_version": "3", "scope": "incoming_only"}, 200
        elif self.path == "/incoming":
            try:
                payload, status = scan_incoming(), 200
            except FileNotFoundError as error:
                payload, status = {"error": str(error)}, 503
        else:
            payload, status = {"error": "Unknown endpoint"}, 404
        self.respond(payload, status)


if __name__ == "__main__":
    TOKEN = os.environ.get('SHIELDLOOP_N8N_TOKEN') or secrets.token_urlsafe(32)
    print("ShieldLoop bridge: http://127.0.0.1:8765", flush=True)
    print("POST /analyze uses Groq. Incoming-only review; source documents stay unchanged.", flush=True)
    print("Use n8n Header Auth: name X-ShieldLoop-Token; value below (keep private):", flush=True)
    print(TOKEN, flush=True)
    print("Without SHIELDLOOP_N8N_TOKEN, this token changes on restart.", flush=True)
    HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
