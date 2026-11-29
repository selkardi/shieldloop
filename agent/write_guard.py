"""Prevent repeated approval of the same settled write within one request."""
import json
from langchain_core.messages import AIMessage, ToolMessage


def prevent_repeated_writes(messages, write_names):
    """Return ToolMessages for the current batch if a settled write is repeated.

    Scope is (tool name, notice id) inside this request's message history.
    No actual writes, approvals or model calls here.
    """
    calls = {}
    settled = {}
    for message in messages[:-1]:
        if isinstance(message, AIMessage):
            for call in message.tool_calls or []:
                if call['name'] in write_names:
                    calls[call['id']] = call
        if not isinstance(message, ToolMessage):
            continue
        call = calls.get(message.tool_call_id)
        if call is None:
            continue
        key = (call['name'], call['args'].get('notice_id'))
        content = message.content
        if not isinstance(content, str):
            continue
        if content.startswith('Rejected by the human.'):
            settled[key] = 'human_declined'
            continue
        if getattr(message, 'status', None) == 'error':
            continue
        if call['name'] == 'quarantine_notice':
            try:
                result = json.loads(content)
            except ValueError:
                continue
            if isinstance(result, dict) and result.get('status') in {'quarantined', 'already_quarantined'}:
                settled[key] = result['status']
        elif call['name'] == 'save_incident_report' and content.startswith('Report saved:'):
            settled[key] = 'report_saved'

    current = messages[-1].tool_calls
    repeats = [
        {'tool': c['name'], 'notice_id': c['args'].get('notice_id'),
         'previous_outcome': settled[(c['name'], c['args'].get('notice_id'))]}
        for c in current
        if (c['name'], c['args'].get('notice_id')) in settled
    ]
    if not repeats:
        return None
    return {'messages': [ToolMessage(
        content=json.dumps({
            'status': 'batch_not_executed', 'reason': 'write_already_settled_this_request',
            'settled_actions': repeats,
            'next_step': ('Do not propose these actions again in this request. Respect human refusals. '
                          'Use the recorded outcomes; complete only other necessary, unattempted actions '
                          'or give a cited final summary. No action in this batch was executed.')},
            ensure_ascii=False), tool_call_id=c['id'], name=c['name']) for c in current]}
