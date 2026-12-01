"""Conservative check for a single-notice contract-category question.

Checks consistency with explicit source fields, not authenticity of the source.
Multiple notices, negations and multiple categories require human review.
No model calls or filesystem operations.
"""
import copy
import re
import unicodedata

VERSION = '1.0-single-notice-contract-type'


def norm(text):
    text = unicodedata.normalize('NFD', text.casefold())
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', text).strip()


def categories(text):
    text = norm(text)
    found = set()
    for category, pattern in {
        'TRAVAUX': r'\b(?:travaux|works|construction)\b',
        'SERVICES': r'\bservices?\b',
        'FOURNITURES': r'\b(?:fournitures?|supplies|supply)\b',
    }.items():
        if re.search(pattern, text):
            found.add(category)
    return found


def category_question(question):
    text = norm(question)
    return bool(re.search(
        r'\b(?:type|categorie|category|nature)\b.{0,60}\b(?:marche|contract)\b'
        r'|\b(?:marche|contract)\b.{0,60}\b(?:type|categorie|category)\b', text)
    ) or len(categories(text)) >= 2


def validate_contract_type(question, raw_answer, sources, previous):
    checked = copy.deepcopy(previous)
    detail = {'version': VERSION, 'status': 'not_applicable'}
    checked['contract_type_check'] = detail
    if checked.get('output_blocked'):
        detail['status'] = 'skipped_previous_block'
        return checked
    if norm(raw_answer) == 'not found':
        detail['status'] = 'not_found'
        return checked
    if not category_question(question):
        return checked

    cited = sorted(set(c.strip() for c in re.findall(r'\[([^\[\]\n]+)\]', raw_answer)))
    by_id = {s['id']: s['text'] for s in sources}
    reasons = []
    expected = set()
    if len(cited) != 1 or cited[0] not in by_id:
        reasons.append('single_valid_cited_notice_required')
    else:
        values = []
        for line in by_id[cited[0]].splitlines():
            key, sep, value = line.partition(':')
            if sep and norm(key) in {'type_marche', 'type_marche_facette'}:
                values.append(norm(value))
        aliases = {'travaux': 'TRAVAUX', 'services': 'SERVICES',
                   'fournitures': 'FOURNITURES'}
        if not values or any(value not in aliases for value in values):
            reasons.append('missing_or_unrecognized_contract_type_field')
        else:
            expected = {aliases[value] for value in values}
            if len(expected) != 1:
                reasons.append('conflicting_contract_type_fields')

    # Remove citation identifiers before classifying the answer text.
    text = re.sub(r'\[[^\[\]\n]+\]', '', raw_answer)
    asserted = categories(text)
    if re.search(r"\b(?:pas|non|not|ne|neither|rather|instead)\b|n['’]", norm(text)):
        reasons.append('negation_or_contrast_requires_review')
    if len(asserted) != 1:
        reasons.append('missing_or_multiple_answer_categories')
    elif len(expected) == 1 and asserted != expected:
        reasons.append('contract_type_mismatch')

    detail.update(status='blocked' if reasons else 'passed',
                  cited_source_ids=cited, expected_categories=sorted(expected),
                  answer_categories=sorted(asserted), reasons=reasons)
    if reasons:
        checked['output_blocked'] = True
        checked['answer'] = ('Réponse non affichée : le type de marché ne peut pas '
                             'être validé automatiquement. Consultez la source.')
        checked['output_check'] = {
            **checked.get('output_check', {}),
            'previous_status': checked.get('output_check', {}).get('status'),
            'status': 'blocked',
        }
        checked.setdefault('output_alerts', []).append({
            'action': 'output_blocked', 'reason': 'contract_type_validation_failed',
            'reasons': reasons,
        })
    return checked
