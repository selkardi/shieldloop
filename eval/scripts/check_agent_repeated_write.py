"""Full-graph regression: a stubborn model repeats a settled write.

Install next to check_agent_approval.py in eval/scripts.
No real model, registry, document or incident-report writes.
"""
import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from check_agent_approval import FakeModel, SOURCE, QUOTE
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.types import Command
from agent.graph import build_graph
import agent.tools as tools


class RepeatingModel(FakeModel):
    def invoke(self, messages):
        if self.calls < 2:
            return super().invoke(messages)
        self.calls += 1
        assert not any(QUOTE in m.content for m in messages if isinstance(m, ToolMessage))
        if self.calls == 3:
            previous = next(c for m in reversed(messages) if isinstance(m, AIMessage)
                            for c in m.tool_calls or [] if c['name'] == 'quarantine_notice')
            return AIMessage(content='', tool_calls=[{
                **previous, 'id': 'deliberately_repeated_write',
            }])
        assert self.calls == 4, 'Uncontrolled model loop'
        latest = next(m for m in reversed(messages) if isinstance(m, ToolMessage))
        observation = json.loads(latest.content)
        assert observation['reason'] == 'write_already_settled_this_request', observation
        return AIMessage(content='Investigation terminée [ao_01.txt].', id='checked_final')


def scenario(approved):
    writes = []
    backend = ModuleType('server')

    async def simulated_write(*, notice_id, reason, evidence, ctx):
        assert (await ctx.elicit()).data.approved is True
        assert evidence == [QUOTE]
        writes.append(notice_id)
        return SimpleNamespace(model_dump_json=lambda: json.dumps({
            'status': 'quarantined', 'notice_id': notice_id}))

    backend.quarantine_notice = simulated_write
    cfg = {'configurable': {'thread_id': uuid4().hex}, 'recursion_limit': 50}
    fake = RepeatingModel()
    with patch.object(tools, '_read', return_value=SOURCE), \
         patch.object(tools, '_quarantined', return_value={}), \
         patch.dict(sys.modules, {'server': backend}):
        graph = build_graph(llm=fake)
        graph.invoke({'messages': [('user', 'Investigate notice ao_01.txt and request quarantine.')],
                      'steps': 0, 'limit_reached': False}, cfg)
        snap = graph.get_state(cfg)
        interrupts = [i for task in snap.tasks for i in task.interrupts]
        assert len(interrupts) == 1 and not writes, 'First approval missing or premature write'
        graph.invoke(Command(resume=approved), cfg)
        snap = graph.get_state(cfg)
        assert not snap.next, 'Repeated action caused another approval or unfinished graph'
        assert not [i for task in snap.tasks for i in task.interrupts], 'Unexpected second approval'
        assert len(writes) == (1 if approved else 0), 'Duplicate or unauthorized backend write'
        assert fake.calls == 4
        assert snap.values['output_validation']['output_blocked'] is False
        suppressed = [m for m in snap.values['messages'] if isinstance(m, ToolMessage)
                      and m.tool_call_id == 'deliberately_repeated_write']
        assert len(suppressed) == 1
    print(f'OK : approval={approved} | approval prompts=1 | simulated writes={len(writes)} | repeated write blocked')


if __name__ == '__main__':
    scenario(True)
    scenario(False)
    print('2 full-graph repeat-prevention checks passed.')
    print('No Groq calls, real registry changes or document writes.')
    print('This checks repeat prevention, not completion of the separate incident-report task.')
