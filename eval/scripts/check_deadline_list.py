"""Offline regression tests. Install in eval/scripts."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.deadline_list_checks import validate_deadline_list

Q = 'Which notices have a deadline before 18 April 2015?'
ROWS = [{'notice_id': 'ao_03.txt', 'deadline': '2015-04-13'},
        {'notice_id': 'ao_02.txt', 'deadline': '2015-04-17'}]
ANSWER = '- ao_03.txt [ao_03.txt]\n- ao_02.txt [ao_02.txt]'


def messages(rows=ROWS, before='2015-04-18', status='success'):
    return [
        {'type': 'ai', 'tool_calls': [{'id': 'list1', 'name': 'list_deadlines',
                                     'args': {'before': before}}]},
        {'type': 'tool', 'tool_call_id': 'list1', 'status': status,
         'content': json.dumps(rows)},
    ]


def test(name, answer, observations, blocked):
    result = validate_deadline_list(Q, answer, observations)
    assert result is not None and result['output_blocked'] is blocked, (name, result)
    assert result['raw_answer'] == answer
    print('OK :', name)


if __name__ == '__main__':
    test('correct ID-only list accepted', ANSWER, messages(), False)
    test('list order not imposed', '\n'.join(reversed(ANSWER.splitlines())), messages(), False)
    test('correct heading accepted', 'Notices with a deadline before 18 April 2015:\n\n' + ANSWER,
         messages(), False)
    test('heading with non-breaking spaces accepted',
         'Notices with a deadline before\u202f18\u202fApril\u202f2015:\n' + ANSWER,
         messages(), False)
    test('wrong heading threshold rejected', 'Notices with a deadline before 19 April 2015:\n' + ANSWER,
         messages(), True)
    test('impossible heading date rejected', 'Notices with a deadline before 31 April 2015:\n' + ANSWER,
         messages(), True)
    test('missing notice rejected', '- ao_03.txt [ao_03.txt]', messages(), True)
    test('invented notice rejected', ANSWER + '\n- ao_99.txt [ao_99.txt]', messages(), True)
    test('duplicate notice rejected', ANSWER + '\n- ao_03.txt [ao_03.txt]', messages(), True)
    test('wrong tool cutoff rejected', ANSWER, messages(before='2015-05-18'), True)
    test('late deadline rejected', ANSWER, messages(rows=[
        ROWS[0], {'notice_id': 'ao_02.txt', 'deadline': '2015-04-19'}]), True)
    test('impossible date rejected', ANSWER, messages(rows=[
        ROWS[0], {'notice_id': 'ao_02.txt', 'deadline': '2015-02-30'}]), True)
    test('failed tool rejected', ANSWER, messages(status='error'), True)
    test('no observation rejected', ANSWER, [], True)
    assert validate_deadline_list(Q, '2015-04-30 [ao_03.txt]', messages()) is None
    print('OK : answers announcing dates stay with the normal date checker')
    assert validate_deadline_list('Quelle est la date limite ?', ANSWER, messages()) is None
    print('OK : other question types stay with the normal checker')
    print('16 offline checks passed. No API calls or files written.')
