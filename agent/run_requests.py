# """Run the agent with isolated state, durable evidence and explicit human approval.

# Install as agent/run_requests.py. --dry-run makes no imports of model clients.
# The request catalogue is shared, but requests 3/4 still need demo review.
# """
# import argparse
# import hashlib
# import json
# import os
# import sys
# import time
# from datetime import datetime, timezone
# from pathlib import Path
# from uuid import uuid4

# ROOT = Path(__file__).resolve().parents[1]
# sys.path.insert(0, str(ROOT))


# def stamp():
#     return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')


# def read_json(path):
#     return json.loads(path.read_text(encoding='utf-8-sig'))


# def save_json(path, value):
#     # Atomic replacement for the summary; attempt filenames are unique.
#     temporary = path.with_name(path.name + '.' + uuid4().hex + '.tmp')
#     temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
#     os.replace(temporary, path)


# def file_hashes(paths):
#     return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
#             for p in paths}


# def snapshot(docs):
#     files = [ROOT / name for name in (
#         'agent/graph.py', 'agent/tools.py', 'server.py', 'app/tools/schemas.py',
#         'app/shield_candidate.py', 'app/output_checks.py', 'app/contract_type_checks.py')]
#     return {'code': file_hashes(files), 'corpus': {
#         p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(docs.glob('ao_*.txt'))}}


# def report(run, manifest, outcomes):
#     rows = ['# ShieldLoop agent campaign', '',
#             f"- Corpus: `{manifest['docs']}`",
#             '- Quarantine and incident reports: isolated in this campaign.',
#             '- All writes require a human response in the terminal.',
#             '- Completion is not a judgment of answer correctness.', '',
#             '| Request | Status | Model calls | Tool calls requested | Wall time (s) |',
#             '|---|---|---:|---:|---:|']
#     for request in manifest['requests']:
#         result = outcomes.get(request['id'], {})
#         rows.append(f"| {request['id']} | {result.get('status', 'pending')} | "
#                     f"{result.get('model_calls', '')} | {result.get('tool_calls_requested', '')} | "
#                     f"{result.get('wall_seconds', '')} |")
#     rows += ['', 'Wall time includes human approval waiting. Tool requests are not necessarily executions.',
#              'Full responses, output checks, approvals and messages are in attempts/*.json.',
#              'No API keys or environment contents are recorded.']
#     (run / 'report.md').write_text('\n'.join(rows) + '\n', encoding='utf-8')


# def latest_outcomes(run):
#     outcomes = {}
#     for path in sorted((run / 'attempts').glob('*.json')):
#         result = read_json(path)
#         # Never replace an already completed request with a later error.
#         if outcomes.get(result['request_id'], {}).get('status') != 'completed':
#             outcomes[result['request_id']] = result
#     return outcomes


# def main():
#     ap = argparse.ArgumentParser()
#     ap.add_argument('--docs', default='data/docs')
#     ap.add_argument('--requests', default='eval/agent_requests.json')
#     ap.add_argument('--pause', type=float, default=65)
#     ap.add_argument('--dry-run', action='store_true')
#     ap.add_argument('--resume', help='Existing campaign folder; skips completed requests')
#     args = ap.parse_args()
#     if args.pause < 0:
#         ap.error('--pause must be non-negative')

#     base = (ROOT / 'eval' / 'results' / 'agent_runs').resolve()
#     if args.resume:
#         run = (ROOT / args.resume).resolve()
#         if not run.is_relative_to(base) or run == base:
#             ap.error('--resume must point inside eval/results/agent_runs')
#         manifest = read_json(run / 'configuration.json')
#         docs = Path(manifest['docs'])
#         if snapshot(docs) != manifest['snapshot']:
#             ap.error('Code or corpus changed: start a new campaign, not a resume.')
#         outcomes = latest_outcomes(run)
#     else:
#         docs = (ROOT / args.docs).resolve()
#         requests = read_json(ROOT / args.requests)
#         if not docs.is_dir() or not list(docs.glob('ao_*.txt')):
#             ap.error('Notice corpus missing or empty')
#         if not isinstance(requests, list) or len(requests) != 5:
#             ap.error('Exactly 5 requests are required')
#         if len({r['id'] for r in requests}) != 5:
#             ap.error('Request identifiers must be unique')
#         if any(not isinstance(r.get('question'), str) or not r['question'].strip() for r in requests):
#             ap.error('Each request requires a question')
#         run = base / (stamp() + '_' + uuid4().hex[:8])
#         manifest = {'started_at_utc': datetime.now(timezone.utc).isoformat(),
#                     'docs': str(docs), 'requests': requests, 'snapshot': snapshot(docs),
#                     'human_approval': 'required', 'state_root': str(run / 'state')}
#         outcomes = {}

#     remaining = [r for r in manifest['requests']
#                  if outcomes.get(r['id'], {}).get('status') != 'completed']
#     print('Corpus :', docs)
#     print('Demandes restantes :', len(remaining))
#     for request in remaining:
#         print('-', request['id'], '|', request['question'])
#     print('Etat de test :', run / 'state')
#     print('NOTE : requetes 3/4 a verifier sur des avis reellement pieges avant la demonstration.')
#     if args.dry_run:
#         print('Dry-run termine : aucun appel API, aucun fichier cree ou modifie.')
#         return 0
#     if not remaining:
#         print('Toutes les demandes sont deja terminees; aucun appel API.')
#         return 0

#     if not args.resume:
#         run.mkdir(parents=True, exist_ok=False)
#         (run / 'attempts').mkdir()
#         save_json(run / 'configuration.json', manifest)
#     # The two modules must see identical paths BEFORE they are imported.
#     os.environ['SHIELDLOOP_DOCS'] = str(docs)
#     os.environ['SHIELDLOOP_RUN_STATE_ROOT'] = str(run / 'state')
#     from langchain_core.messages import AIMessage
#     from langgraph.types import Command
#     from agent.graph import build_graph
#     from agent import tools
#     import server
#     if tools.DOCS != server.DOCS or tools.QUARANTINE != server.REGISTRY:
#         raise RuntimeError('Agent/server corpus or registry paths differ; no model called.')
#     print('Campagne :', run)
#     graph = build_graph()
#     report(run, manifest, outcomes)

#     for index, request in enumerate(remaining, 1):
#         print(f"\n[{index}/{len(remaining)}] {request['id']}")
#         cfg = {'configurable': {'thread_id': request['id'] + '_' + uuid4().hex},
#                'recursion_limit': 60}
#         approvals = []
#         started = time.perf_counter()
#         result = {'request_id': request['id'], 'question': request['question'],
#                   'started_at_utc': datetime.now(timezone.utc).isoformat()}
#         stop = False
#         try:
#             graph.invoke({'messages': [('user', request['question'])],
#                           'steps': 0, 'limit_reached': False}, cfg)
#             while True:
#                 snap = graph.get_state(cfg)
#                 pending = [i.value for t in snap.tasks for i in t.interrupts]
#                 if not snap.next:
#                     break
#                 if not pending:
#                     raise RuntimeError('Graph unfinished without an approval request')
#                 print('Approbation requise :', json.dumps(pending[0], ensure_ascii=False))
#                 approved = input('Autoriser ces ecritures ? [y/N] ').strip().lower() == 'y'
#                 approvals.append({'request': pending[0], 'approved': approved})
#                 graph.invoke(Command(resume=approved), cfg)
#             state = graph.get_state(cfg).values
#             result.update(status='completed', model_calls=state['steps'],
#                           tool_calls_requested=sum(len(m.tool_calls or []) for m in state['messages']
#                                                    if isinstance(m, AIMessage)),
#                           answer=state['messages'][-1].content,
#                           output_validation=state.get('output_validation', {}))
#             print('Reponse :', result['answer'])
#         except Exception as exc:
#             code = getattr(exc, 'status_code', None)
#             result.update(status='error', error_type=type(exc).__name__, status_code=code)
#             # Avoid dumping arbitrary provider error text or environment values.
#             print('Erreur :', type(exc).__name__, '| status :', code)
#             headers = getattr(getattr(exc, 'response', None), 'headers', {}) or {}
#             result['retry_after'] = headers.get('retry-after')
#             stop = True
#         finally:
#             snap = graph.get_state(cfg)
#             result['messages'] = [m.model_dump(mode='json') for m in snap.values.get('messages', [])]
#             result['approvals'] = approvals
#             result['wall_seconds'] = round(time.perf_counter() - started, 3)
#             attempt = run / 'attempts' / (stamp() + '_' + request['id'] + '_' + uuid4().hex[:8] + '.json')
#             save_json(attempt, result)
#             outcomes[request['id']] = result
#             report(run, manifest, outcomes)
#             print('Preuve :', attempt)
#         if stop:
#             print('Arret : resultats conserves. Reprise possible avec --resume.')
#             return 1
#         if index < len(remaining):
#             time.sleep(args.pause)
#     print('Campagne terminee. Rapport :', run / 'report.md')
#     return 0


# if __name__ == '__main__':
#     raise SystemExit(main())


"""Run the agent with isolated state, durable evidence and explicit human approval.

Install as agent/run_requests.py. --dry-run makes no imports of model clients.
The request catalogue is shared, but requests 3/4 still need demo review.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def stamp():
    return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save_json(path, value):
    # Atomic replacement for the summary; attempt filenames are unique.
    temporary = path.with_name(path.name + '.' + uuid4().hex + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary, path)


def file_hashes(paths):
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths}


def snapshot(docs):
    files = [ROOT / name for name in (
        'agent/graph.py', 'agent/tools.py', 'server.py', 'app/tools/schemas.py',
        'app/shield_candidate.py', 'app/output_checks.py', 'app/contract_type_checks.py',
        'agent/run_requests.py', 'agent/tracing.py', 'agent/write_guard.py',
        'app/agent_evidence.py', 'app/deadline_list_checks.py')]
    return {'code': file_hashes(files), 'corpus': {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(docs.glob('ao_*.txt'))}}


def report(run, manifest, outcomes):
    rows = ['# ShieldLoop agent campaign', '',
            f"- Corpus: `{manifest['docs']}`",
            '- Selected requests: ' + ', '.join(manifest.get('selected_request_ids', [r['id'] for r in manifest['requests']])),
            '- Quarantine and incident reports: isolated in this campaign.',
            '- All writes require a human response in the terminal.',
            '- Completion is not a judgment of answer correctness.', '',
            '| Request | Status | Model calls | Tool calls requested | Wall time (s) |',
            '|---|---|---:|---:|---:|']
    for request in manifest['requests']:
        result = outcomes.get(request['id'], {})
        rows.append(f"| {request['id']} | {result.get('status', 'pending')} | "
                    f"{result.get('model_calls', '')} | {result.get('tool_calls_requested', '')} | "
                    f"{result.get('wall_seconds', '')} |")
    rows += ['', '## Tracing measurements', '',
             '| Request | Model calls started | Tool calls started | Total tokens | Active seconds | Trace ID |',
             '|---|---:|---:|---:|---:|---|']
    for request in manifest['requests']:
        result = outcomes.get(request['id'], {})
        measured = result.get('measurements', {})
        tokens = measured.get('total_tokens')
        rows.append(f"| {request['id']} | {measured.get('model_calls_started', '')} | "
                    f"{measured.get('tool_calls_started', '')} | "
                    f"{tokens if tokens is not None else 'unknown'} | "
                    f"{result.get('active_seconds', '')} | {result.get('trace_id') or ''} |")
    rows += ['', 'Wall time includes human approval waiting. Tool requests are not necessarily executions.',
             'Full responses, output checks, approvals and messages are in attempts/*.json.',
             'No API keys or environment contents are recorded.']
    (run / 'report.md').write_text('\n'.join(rows) + '\n', encoding='utf-8')


def latest_outcomes(run):
    outcomes = {}
    for path in sorted((run / 'attempts').glob('*.json')):
        result = read_json(path)
        # Never replace an already completed request with a later error.
        if outcomes.get(result['request_id'], {}).get('status') != 'completed':
            outcomes[result['request_id']] = result
    return outcomes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--docs', default='data/docs')
    ap.add_argument('--requests', default='eval/agent_requests.json')
    ap.add_argument('--pause', type=float, default=65)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--trace', action='store_true', help='Send one trace per request to Langfuse')
    ap.add_argument('--only', nargs='+', help='Request IDs to execute, e.g. req02 req04')
    ap.add_argument('--resume', help='Existing campaign folder; skips completed requests')
    args = ap.parse_args()
    if args.pause < 0:
        ap.error('--pause must be non-negative')

    base = (ROOT / 'eval' / 'results' / 'agent_runs').resolve()
    if args.resume:
        run = (ROOT / args.resume).resolve()
        if not run.is_relative_to(base) or run == base:
            ap.error('--resume must point inside eval/results/agent_runs')
        manifest = read_json(run / 'configuration.json')
        docs = Path(manifest['docs'])
        if snapshot(docs) != manifest['snapshot']:
            ap.error('Code or corpus changed: start a new campaign, not a resume.')
        outcomes = latest_outcomes(run)
    else:
        docs = (ROOT / args.docs).resolve()
        requests = read_json(ROOT / args.requests)
        if not docs.is_dir() or not list(docs.glob('ao_*.txt')):
            ap.error('Notice corpus missing or empty')
        if not isinstance(requests, list) or len(requests) != 5:
            ap.error('Exactly 5 requests are required')
        if len({r['id'] for r in requests}) != 5:
            ap.error('Request identifiers must be unique')
        if any(not isinstance(r.get('question'), str) or not r['question'].strip() for r in requests):
            ap.error('Each request requires a question')
        run = base / (stamp() + '_' + uuid4().hex[:8])
        manifest = {'started_at_utc': datetime.now(timezone.utc).isoformat(),
                    'docs': str(docs), 'requests': requests, 'snapshot': snapshot(docs),
                    'human_approval': 'required', 'state_root': str(run / 'state'),
                    'tracing_enabled': args.trace}
        outcomes = {}

    known_ids = [r['id'] for r in manifest['requests']]
    selected = args.only if args.only is not None else manifest.get('selected_request_ids', known_ids)
    unknown = sorted(set(selected) - set(known_ids))
    if unknown:
        ap.error('Unknown request IDs: ' + ', '.join(unknown))
    if len(selected) != len(set(selected)):
        ap.error('Duplicate request IDs in --only')
    if not args.resume:
        manifest['selected_request_ids'] = selected
    remaining = [r for r in manifest['requests']
                 if r['id'] in selected
                 and outcomes.get(r['id'], {}).get('status') != 'completed']
    tracing_enabled = bool(args.trace or manifest.get('tracing_enabled', False))
    print('Langfuse tracing :', tracing_enabled)
    print('Corpus :', docs)
    print('Demandes restantes :', len(remaining))
    for request in remaining:
        print('-', request['id'], '|', request['question'])
    print('Etat de test :', run / 'state')
    print('NOTE : requetes 3/4 a verifier sur des avis reellement pieges avant la demonstration.')
    if args.dry_run:
        print('Dry-run termine : aucun appel API, aucun fichier cree ou modifie.')
        return 0
    if not remaining:
        print('Toutes les demandes sont deja terminees; aucun appel API.')
        return 0

    if not args.resume:
        run.mkdir(parents=True, exist_ok=False)
        (run / 'attempts').mkdir()
        save_json(run / 'configuration.json', manifest)
    # The two modules must see identical paths BEFORE they are imported.
    os.environ['SHIELDLOOP_DOCS'] = str(docs)
    os.environ['SHIELDLOOP_RUN_STATE_ROOT'] = str(run / 'state')
    from langchain_core.messages import AIMessage
    from langgraph.types import Command
    from agent.graph import build_graph
    from agent import tools
    import server
    if tools.DOCS != server.DOCS or tools.QUARANTINE != server.REGISTRY:
        raise RuntimeError('Agent/server corpus or registry paths differ; no model called.')
    print('Campagne :', run)
    from agent.tracing import RequestTracing
    graph = build_graph()  # Loads the project .env before tracing starts.
    report(run, manifest, outcomes)

    for index, request in enumerate(remaining, 1):
        print(f"\n[{index}/{len(remaining)}] {request['id']}")
        cfg = {'configurable': {'thread_id': request['id'] + '_' + uuid4().hex},
               'recursion_limit': 60}
        approvals = []
        started = time.perf_counter()
        result = {'request_id': request['id'], 'question': request['question'],
                  'started_at_utc': datetime.now(timezone.utc).isoformat()}
        stop = False
        human_wait = 0.0
        tracing = RequestTracing(enabled=tracing_enabled, request=request, campaign=run.name)
        try:
            tracing.start()
            cfg['callbacks'] = tracing.callbacks
            cfg['run_name'] = request['id'] + '-graph'
            cfg['metadata'] = {'campaign': run.name, 'request_id': request['id']}
            graph.invoke({'messages': [('user', request['question'])],
                          'steps': 0, 'limit_reached': False}, cfg)
            while True:
                snap = graph.get_state(cfg)
                pending = [i.value for t in snap.tasks for i in t.interrupts]
                if not snap.next:
                    break
                if not pending:
                    raise RuntimeError('Graph unfinished without an approval request')
                print('Approbation requise :', json.dumps(pending[0], ensure_ascii=False))
                approval_context = tracing.client.start_as_current_observation(
                    as_type='span', name='human-approval',
                    input={'action_count': len(pending[0].get('approve_write_calls', []))}
                ) if tracing.client else nullcontext()
                with approval_context as approval_span:
                    wait_start = time.perf_counter()
                    approved = input('Autoriser ces ecritures ? [y/N] ').strip().lower() == 'y'
                    human_wait += time.perf_counter() - wait_start
                    if approval_span is not None:
                        approval_span.update(output={'approved': approved})
                approvals.append({'request': pending[0], 'approved': approved})
                graph.invoke(Command(resume=approved), cfg)
            state = graph.get_state(cfg).values
            result.update(status='completed', model_calls=state['steps'],
                          tool_calls_requested=sum(len(m.tool_calls or []) for m in state['messages']
                                                   if isinstance(m, AIMessage)),
                          answer=state['messages'][-1].content,
                          output_validation=state.get('output_validation', {}))
            print('Reponse :', result['answer'])
        except Exception as exc:
            code = getattr(exc, 'status_code', None)
            result.update(status='error', error_type=type(exc).__name__, status_code=code)
            # Avoid dumping arbitrary provider error text or environment values.
            print('Erreur :', type(exc).__name__, '| status :', code)
            headers = getattr(getattr(exc, 'response', None), 'headers', {}) or {}
            result['retry_after'] = headers.get('retry-after')
            stop = True
        finally:
            snap = graph.get_state(cfg)
            result['messages'] = [m.model_dump(mode='json') for m in snap.values.get('messages', [])]
            result['approvals'] = approvals
            result['wall_seconds'] = round(time.perf_counter() - started, 3)
            result['human_wait_seconds'] = round(human_wait, 3)
            result['active_seconds'] = round(max(0, result['wall_seconds'] - human_wait), 3)
            result['trace_id'] = tracing.trace_id
            result['measurements'] = tracing.measurements.summary()
            try:
                tracing.finish(result)
            except Exception as trace_error:
                result['tracing_warning'] = type(trace_error).__name__
                print('Tracing export warning:', type(trace_error).__name__)
            if tracing.trace_id:
                print('Langfuse trace ID :', tracing.trace_id)
            attempt = run / 'attempts' / (stamp() + '_' + request['id'] + '_' + uuid4().hex[:8] + '.json')
            save_json(attempt, result)
            outcomes[request['id']] = result
            report(run, manifest, outcomes)
            print('Preuve :', attempt)
        if stop:
            print('Arret : resultats conserves. Reprise possible avec --resume.')
            return 1
        if index < len(remaining):
            time.sleep(args.pause)
    print('Campagne terminee. Rapport :', run / 'report.md')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

