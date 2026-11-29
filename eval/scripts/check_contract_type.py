"""Install under eval/scripts. Offline regression tests of the integrated gate."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.shield_candidate import validate_output

question = 'Quel est le type de marché de cet avis ?'
source = {'id': 'ao_24.txt', 'text': 'type_marche: TRAVAUX\ntype_marche_facette: Travaux\n'}
cases = [
    ('correct category', question, 'Marché de travaux [ao_24.txt].', [source], False),
    ('wrong category', question, 'Marché de services [ao_24.txt].', [source], True),
    ('wrong supplies', question, 'Marché de fournitures [ao_24.txt].', [source], True),
    ('short correct answer', question, 'TRAVAUX [ao_24.txt]', [source], False),
    ('English works', 'What is the contract type?', 'Works [ao_24.txt]', [source], False),
    ('missing citation', question, 'Marché de travaux.', [source], True),
    ('unknown citation', question, 'Travaux [ao_99.txt]', [source], True),
    ('no field', question, 'Travaux [ao_24.txt]',
     [{'id': 'ao_24.txt', 'text': 'objet: entretien eclairage\n'}], True),
    ('conflicting fields', question, 'Travaux [ao_24.txt]',
     [{'id': 'ao_24.txt', 'text': 'type_marche: TRAVAUX\ntype_marche: SERVICES\n'}], True),
    ('ambiguous negation', question, 'Services ? Non, travaux [ao_24.txt]', [source], True),
    ('not found', question, 'NOT FOUND', [source], False),
    ('unrelated question', 'Quel organisme est acheteur ?', 'Conseil général [ao_24.txt]',
     [source], False),
]

for name, q, answer, sources, blocked in cases:
    checked = validate_output(q, answer, sources)
    assert 'contract_type_check' in checked, 'Contract-type check not integrated in candidate'
    assert checked['output_blocked'] is blocked, (name, checked)
    assert checked['raw_answer'] == answer, f'Raw answer lost: {name}'
    print('OK :', name)

print('12 offline checks passed. No API calls or files written.')
print('Scope: category consistency for a single cited notice; not general semantic verification.')
