"""Persistent intake-review reservations, independent of LLM calls.

No expiry: a waiting human form must not silently acquire a second reviewer.
Release explicitly after an interrupted execution; its old review_id is invalid.
This module assumes the bridge's single HTTPServer writer.
"""
import json
import re
import secrets
from datetime import datetime, timezone


def validate_identity(data, required):
    if not isinstance(data, dict) or set(data) != set(required):
        raise ValueError('Required fields: ' + ', '.join(required))
    if not isinstance(data['notice_id'], str) or not re.fullmatch(r'ao_\d{2,3}\.txt', data['notice_id']):
        raise ValueError('Invalid notice_id.')
    if not isinstance(data['event_id'], str) or not re.fullmatch(r'[0-9a-f]{64}', data['event_id']):
        raise ValueError('Invalid event_id.')


def claim_review(data, records, decisions, reviews):
    validate_identity(data, ('notice_id', 'event_id'))
    event = data['event_id']
    if (decisions / (event + '.json')).exists():
        return {**data, 'acquired': False, 'reservation_status': 'already_decided'}
    record = next((r for r in records if r.get('notice_id') == data['notice_id']
                   and r.get('event_id') == event), None)
    if not record or record.get('status') != 'needs_review':
        raise ValueError('Current suspicious notice not found; restart the scan.')
    reviews.mkdir(parents=True, exist_ok=True)
    target = reviews / (event + '.json')
    reservation = {**data, 'review_id': secrets.token_hex(24),
                   'reserved_at': datetime.now(timezone.utc).isoformat()}
    try:
        with target.open('x', encoding='utf-8') as file:
            json.dump(reservation, file, ensure_ascii=False, indent=2)
    except FileExistsError:
        return {**data, 'acquired': False, 'reservation_status': 'already_pending'}
    return {**record, **reservation, 'acquired': True, 'reservation_status': 'pending'}


def verify_review(data, reviews, decision=False):
    required = ('notice_id', 'event_id', 'review_id', 'decision') if decision else ('notice_id', 'event_id', 'review_id')
    validate_identity(data, required)
    review_id = data['review_id']
    if not isinstance(review_id, str) or not re.fullmatch(r'[0-9a-f]{48}', review_id):
        raise ValueError('Missing or invalid review_id; reserve the review first.')
    path = reviews / (data['event_id'] + '.json')
    if not path.is_file():
        raise ValueError('No active reservation; do not reuse an old form.')
    stored = json.loads(path.read_text(encoding='utf-8'))
    if stored['notice_id'] != data['notice_id'] or not secrets.compare_digest(stored['review_id'], review_id):
        raise ValueError('This form belongs to another or cancelled review.')
    return stored


def release_review(data, reviews, decisions):
    verify_review(data, reviews)
    if (decisions / (data['event_id'] + '.json')).exists():
        raise ValueError('Decision already recorded; cannot reopen it here.')
    (reviews / (data['event_id'] + '.json')).unlink()
    return {'event_id': data['event_id'], 'status': 'released',
            'message': 'The old form can no longer record a decision. Scan again for a new review.'}
