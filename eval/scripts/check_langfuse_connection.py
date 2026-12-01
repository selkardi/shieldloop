"""Send one synthetic trace to Langfuse; no Groq calls or document reads."""
import os
from importlib.metadata import version
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

ROOT = Path(__file__).resolve().parents[2]
env_file = ROOT / '.env'
values = dotenv_values(env_file)
for key in ('LANGFUSE_PUBLIC_KEY', 'LANGFUSE_SECRET_KEY', 'LANGFUSE_BASE_URL'):
    if not values.get(key):
        raise RuntimeError(f'Missing {key} in the project .env file.')
    if os.environ.get(key) and os.environ[key] != values[key]:
        raise RuntimeError(f'{key} differs between terminal and .env; resolve this before continuing.')
load_dotenv(env_file)

from langfuse import get_client

print('Langfuse SDK :', version('langfuse'))
client = get_client()
with client.start_as_current_observation(
    as_type='span',
    name='ShieldLoop-connection-test',
    input={'test': 'synthetic connection check; no model call'},
) as span:
    trace_id = client.get_current_trace_id()
    if not trace_id:
        raise RuntimeError('No active trace ID. Check whether tracing is disabled.')
    span.update(output={'status': 'local test completed', 'groq_calls': 0})

client.flush()
print('Trace ID :', trace_id)
print('Export attempted. Check the Langfuse project for: ShieldLoop-connection-test')
print('A printed ID alone does not confirm ingestion; verify it in the dashboard.')
print('No Groq call. No project documents or API keys included in the trace.')
