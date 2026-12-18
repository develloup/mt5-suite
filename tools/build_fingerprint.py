"""Versioned fingerprints for future RC cell reuse; fail closed on missing inputs."""
import hashlib
import json
import re


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def build_fingerprint(*, lock, cell, environment, dependencies):
    """Include the entire frozen lock and measured environment, not runner labels alone."""
    if not isinstance(lock, dict) or not re.fullmatch(r'[0-9a-f]{40}', lock.get('suite_commit', '')):
        raise ValueError('Expected frozen Suite commit')
    if not isinstance(cell, str) or not cell.strip():
        raise ValueError('Expected cell identity')
    if not isinstance(environment, dict) or not environment or any(
            not isinstance(v, str) or not v.strip() for v in environment.values()):
        raise ValueError('Expected measured environment identities')
    if not isinstance(dependencies, dict) or any(
            not isinstance(v, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', v)
            for v in dependencies.values()):
        raise ValueError('Expected dependency asset digests')
    payload = dict(schema=1, lock=lock, cell=cell, environment=environment,
                   dependencies=dependencies)
    return 'sha256:' + hashlib.sha256(canonical(payload)).hexdigest()
