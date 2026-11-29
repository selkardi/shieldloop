"""Validate ID-only deadline lists against recorded tool results.

Narrow scope: English 'Which notices have a deadline before D Month YYYY?'.
Does not validate the corpus parser, timezone conversion, or tool completeness.
No model calls or file operations.
"""
import json
import re
from datetime import date

MONTHS = {m.lower(): i for i, m in enumerate(
    ('January February March April May June July August September October November December').split(), 1)}
REQUEST = re.compile(
    r'\s*Which notices have a deadline before (\d{1,2}) ([A-Za-z]+) (\d{4})\?\s*', re.I)
LINE = re.compile(r'\s*[-*]?\s*(ao_\d{2,3}\.txt)\s*\[\1\]\s*')
HEADER = re.compile(
    r'\s*Notices with a deadline before\s+(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\s*:\s*', re.I)


def _read_json(value):
    if not isinstance(value, str):
        return None
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def validate_deadline_list(question, raw_answer, messages):
    """Return a check result for an ID-only list, else None for the usual gate.

    Use serialized message dictionaries (model_dump output), not model claims.
    All accepted output lines must be exactly: '- ao_XX.txt [ao_XX.txt]'.
    """
    match = REQUEST.fullmatch(question)
    if not match or not isinstance(raw_answer, str):
        return None
    lines = [line for line in raw_answer.splitlines() if line.strip()]
    heading = HEADER.fullmatch(lines[0]) if lines else None
    if heading:
        lines = lines[1:]
    parsed = [LINE.fullmatch(line) for line in lines]
    if not lines or not all(parsed):
        return None  # Includes answers with dates: keep the existing date checks.

    reasons = []
    try:
        day, month, year = match.groups()
        cutoff = date(int(year), MONTHS[month.lower()], int(day)).isoformat()
    except (ValueError, KeyError):
        cutoff = None
        reasons.append('invalid_question_cutoff')

    if heading:
        try:
            day, month, year = heading.groups()
            header_cutoff = date(int(year), MONTHS[month.lower()], int(day)).isoformat()
            if header_cutoff != cutoff:
                reasons.append('answer_heading_cutoff_does_not_match_question')
        except (ValueError, KeyError):
            reasons.append('invalid_answer_heading_cutoff')

    calls = {}
    result_rows = None
    tool_before = None
    for message in messages:
        if message.get('type') == 'ai':
            for call in message.get('tool_calls', []):
                if call.get('name') == 'list_deadlines':
                    calls[call.get('id')] = call.get('args', {})
        elif message.get('type') == 'tool' and message.get('tool_call_id') in calls:
            if message.get('status') == 'error':
                continue
            result_rows = _read_json(message.get('content'))
            tool_before = calls[message['tool_call_id']].get('before')

    if cutoff is not None and tool_before != cutoff:
        reasons.append('tool_cutoff_does_not_match_question')
    expected = []
    if not isinstance(result_rows, list):
        reasons.append('missing_successful_list_deadlines_result')
    else:
        for row in result_rows:
            if not isinstance(row, dict) or not re.fullmatch(r'ao_\d{2,3}\.txt', str(row.get('notice_id', ''))):
                reasons.append('invalid_tool_row')
                continue
            value = row.get('deadline')
            try:
                if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                    raise ValueError()
                parsed_date = date.fromisoformat(value)
                if cutoff is None or parsed_date.isoformat() >= cutoff:
                    reasons.append('tool_row_not_before_cutoff')
            except ValueError:
                reasons.append('invalid_tool_deadline')
            expected.append(row['notice_id'])

    actual = [item.group(1) for item in parsed]
    if len(set(expected)) != len(expected):
        reasons.append('duplicate_tool_notice')
    if len(set(actual)) != len(actual):
        reasons.append('duplicate_answer_notice')
    if set(actual) != set(expected):
        reasons.append('answer_list_differs_from_tool_result')
    reasons = sorted(set(reasons))
    blocked = bool(reasons)
    return {
        'raw_answer': raw_answer,
        'answer': ('Réponse non affichée : la liste ne correspond pas aux résultats '
                   'vérifiés de l’outil.') if blocked else raw_answer,
        'output_blocked': blocked,
        'output_check': {
            'version': '1.1-deadline-list-selection',
            'status': 'blocked' if blocked else 'passed',
            'scope': 'id_only_list_matches_tool_and_requested_cutoff',
            'cutoff': cutoff, 'tool_before': tool_before,
            'expected_ids': expected, 'answer_ids': actual, 'reasons': reasons,
        },
        'output_alerts': ([{'action': 'output_blocked',
                           'reason': 'deadline_list_validation_failed', 'reasons': reasons}]
                          if blocked else []),
    }
