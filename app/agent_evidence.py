"""Process-local evidence references; raw instructions never enter tool summaries.

This cache is not persistent storage and is not itself a quarantine registry.
Only the approved quarantine implementation persists evidence.
"""
from hashlib import sha256

from app.shield_candidate import filter_sources as shield_filter

_EVIDENCE = {}


def digest(text):
    return sha256(text.encode('utf-8')).hexdigest()


def filter_sources(sources):
    cleaned, alerts = shield_filter(sources)
    originals = {source['id']: source['text'] for source in sources}
    enriched = []
    for alert in alerts:
        notice_id = alert['source_id']
        record = {
            'notice_id': notice_id,
            'source_sha256': digest(originals[notice_id]),
            'text': alert['text'],
        }
        reference = 'shield:' + digest(
            notice_id + '\0' + record['source_sha256'] + '\0' + record['text'])
        _EVIDENCE[reference] = record
        enriched.append({**alert, 'evidence_ref': reference})
    return cleaned, enriched


def resolve_evidence(notice_id, references, current_text):
    """Resolve only known references matching the same, unchanged document.

    Call from approved write handling/human preview, not a model-facing read tool.
    """
    if not isinstance(references, list) or not references or len(references) > 5:
        raise ValueError('Provide 1 to 5 shield evidence references.')
    quotes = []
    for reference in references:
        if not isinstance(reference, str) or reference not in _EVIDENCE:
            raise ValueError('Unknown evidence reference; read the notice again.')
        record = _EVIDENCE[reference]
        if record['notice_id'] != notice_id:
            raise ValueError('Evidence belongs to a different notice.')
        if record['source_sha256'] != digest(current_text):
            raise ValueError('Notice changed since detection; read it again.')
        if record['text'] not in current_text:
            raise ValueError('Evidence no longer appears in the notice.')
        if record['text'] not in quotes:
            quotes.append(record['text'])
    return quotes
