"""Langfuse integration plus local per-call measurements.

Install as agent/tracing.py. No secret values or environment contents are logged.
Model/tool inputs and outputs are traced by the official LangChain integration.
"""
import os
import time
from datetime import datetime, timezone

from langchain_core.callbacks import BaseCallbackHandler


class CallMeasurements(BaseCallbackHandler):
    """Measure executed calls, distinct from tool calls merely requested by the model."""
    def __init__(self):
        self.events = {}

    def _start(self, kind, run_id, name):
        key = str(run_id)
        if key not in self.events:
            self.events[key] = {
                'run_id': key, 'kind': kind, 'name': name, 'status': 'started',
                'started_at_utc': datetime.now(timezone.utc).isoformat(),
                '_start': time.perf_counter(),
            }

    def _end(self, run_id, status):
        event = self.events.get(str(run_id))
        if event:
            event.update(status=status, duration_seconds=round(time.perf_counter() - event['_start'], 6))
        return event

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        self._start('model', run_id, (serialized or {}).get('name', 'chat_model'))

    def on_llm_start(self, serialized, prompts, *, run_id, **kwargs):
        self._start('model', run_id, (serialized or {}).get('name', 'llm'))

    def on_llm_end(self, response, *, run_id, **kwargs):
        event = self._end(run_id, 'completed')
        if event is None:
            return
        usage = None
        for group in getattr(response, 'generations', []) or []:
            for generation in group:
                message = getattr(generation, 'message', None)
                candidate = getattr(message, 'usage_metadata', None)
                if candidate:
                    usage = {'input_tokens': candidate.get('input_tokens'),
                             'output_tokens': candidate.get('output_tokens'),
                             'total_tokens': candidate.get('total_tokens')}
                    break
            if usage:
                break
        if usage is None:
            candidate = (getattr(response, 'llm_output', None) or {}).get('token_usage', {})
            usage = {'input_tokens': candidate.get('prompt_tokens'),
                     'output_tokens': candidate.get('completion_tokens'),
                     'total_tokens': candidate.get('total_tokens')}
        # Missing usage is unknown, never invented as zero.
        event['usage'] = usage

    def on_llm_error(self, error, *, run_id, **kwargs):
        self._end(run_id, 'error')

    def on_tool_start(self, serialized, input_str, *, run_id, **kwargs):
        self._start('tool', run_id, (serialized or {}).get('name', 'tool'))

    def on_tool_end(self, output, *, run_id, **kwargs):
        self._end(run_id, 'error' if getattr(output, 'status', None) == 'error' else 'completed')

    def on_tool_error(self, error, *, run_id, **kwargs):
        self._end(run_id, 'error')

    def summary(self):
        events = [{k: v for k, v in event.items() if k != '_start'} for event in self.events.values()]
        models = [e for e in events if e['kind'] == 'model']
        tools = [e for e in events if e['kind'] == 'tool']
        usage = [e.get('usage', {}).get('total_tokens') for e in models]
        known = [n for n in usage if isinstance(n, int) and not isinstance(n, bool)]
        complete = len(known) == len(models)
        return {
            'model_calls_started': len(models), 'tool_calls_started': len(tools),
            'tool_calls_failed': sum(e['status'] == 'error' for e in tools),
            'total_tokens': sum(known) if complete else None,
            'known_total_tokens': sum(known), 'token_usage_complete': complete,
            'events': events,
        }


class RequestTracing:
    def __init__(self, *, enabled, request, campaign):
        self.enabled = enabled
        self.request = request
        self.campaign = campaign
        self.measurements = CallMeasurements()
        self.callbacks = [self.measurements]
        self.client = None
        self.context = None
        self.span = None
        self.trace_id = None

    def start(self):
        if not self.enabled:
            return
        for name in ('LANGFUSE_PUBLIC_KEY', 'LANGFUSE_SECRET_KEY', 'LANGFUSE_BASE_URL'):
            if not os.environ.get(name):
                raise RuntimeError(f'Missing tracing setting: {name}')
        from langfuse import get_client
        from langfuse.langchain import CallbackHandler
        self.client = get_client()
        self.context = self.client.start_as_current_observation(
            as_type='span', name='ShieldLoop-' + self.request['id'],
            input={'question': self.request['question']},
            metadata={'campaign': self.campaign, 'request_id': self.request['id']})
        self.span = self.context.__enter__()
        self.trace_id = self.client.get_current_trace_id()
        self.callbacks.append(CallbackHandler())

    def finish(self, result):
        if self.context is None:
            return
        try:
            self.span.update(
                output={'status': result.get('status'), 'answer': result.get('answer'),
                        'output_validation': result.get('output_validation'),
                        'measurements': result.get('measurements'),
                        'human_wait_seconds': result.get('human_wait_seconds')},
                level='ERROR' if result.get('status') == 'error' else 'DEFAULT')
        finally:
            self.context.__exit__(None, None, None)
            self.client.flush()
