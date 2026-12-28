"""Independent behavior checks for the reference and intentionally defective policy."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from workflow import JobStore, SimulatedProvider, run_worker


def attempt_key(lease):
    return f'{lease.job_id}:{lease.fence}'


def evaluate(candidate=None):
    cases = []
    with TemporaryDirectory() as root:
        store = JobStore(Path(root) / 'jobs.db')
        provider = SimulatedProvider(Path(root) / 'provider.db')
        store.submit('job-a', {'amount': 100})
        first = run_worker(store, provider, 0, timeout=True, key_for=candidate)
        second = run_worker(store, provider, 1, key_for=candidate)
        cases.append({'case': 'lost_response', 'passed': first == 'retry' and second == 'done'
                      and store.get('job-a')['state'] == 'done' and provider.effect_count() == 1,
                      'effects': provider.effect_count()})
    with TemporaryDirectory() as root:
        store = JobStore(Path(root) / 'jobs.db')
        provider = SimulatedProvider(Path(root) / 'provider.db')
        store.submit('job-b', {'amount': 200})
        lease = store.claim(0, ttl=5)
        key = candidate(lease) if candidate else lease.job_id
        provider.execute(key, lease.payload)  # worker crashes before acknowledging completion
        recovered = run_worker(store, provider, 5, key_for=candidate)
        cases.append({'case': 'crash_after_effect', 'passed': recovered == 'done'
                      and store.get('job-b')['state'] == 'done' and provider.effect_count() == 1,
                      'effects': provider.effect_count()})
    return {'passed': sum(c['passed'] for c in cases), 'total': len(cases), 'cases': cases}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', choices=['reference', 'defective'], default='reference')
    args = parser.parse_args()
    result = evaluate(attempt_key if args.candidate == 'defective' else None)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['passed'] == result['total'] else 1)
