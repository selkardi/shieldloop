"""Install in eval/scripts. No model or file writes."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from langchain_core.messages import AIMessage, ToolMessage
from agent.write_guard import prevent_repeated_writes

WRITES = {'quarantine_notice', 'save_incident_report'}


def call(cid, name='quarantine_notice', notice='ao_01.txt'):
    return AIMessage(content='', tool_calls=[{
        'id': cid, 'name': name, 'args': {'notice_id': notice}, 'type': 'tool_call'}])


def test(name, response, next_call, blocked):
    history = [call('old'), ToolMessage(content=response, tool_call_id='old',
                                       name='quarantine_notice'), next_call]
    result = prevent_repeated_writes(history, WRITES)
    assert (result is not None) is blocked, name
    print('OK :', name)


if __name__ == '__main__':
    test('success cannot trigger another approval', '{"status":"quarantined"}', call('new'), True)
    test('already quarantined cannot trigger another approval', '{"status":"already_quarantined"}', call('new'), True)
    test('human refusal cannot trigger another approval',
         'Rejected by the human. Nothing was executed in this batch.', call('new'), True)
    test('different notice remains possible', '{"status":"quarantined"}',
         call('new', notice='ao_02.txt'), False)
    test('incident report remains possible after quarantine', '{"status":"quarantined"}',
         call('new', name='save_incident_report'), False)
    assert prevent_repeated_writes([call('first')], WRITES) is None
    print('OK : first write proposal remains possible')
    print('6 offline checks passed. No API calls or writes.')
