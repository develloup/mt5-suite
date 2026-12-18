"""Transfer only the small, validated standalone recipe via job outputs."""
import json
import os
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf


def restore(raw, digest, path):
    lock = mf.validate(json.loads(raw), locked=True)
    if mf.digest(lock) != digest:
        raise ValueError('Standalone lock digest mismatch')
    mf.write(path, lock)


if __name__ == '__main__':
    path = Path('.marketforge/lock.json')
    if sys.argv[1:] == ['export']:
        lock = mf.validate(mf.read(path), locked=True)
        raw = json.dumps(lock, separators=(',', ':'), ensure_ascii=True)
        if len(raw) > 200_000:
            raise ValueError('Standalone lock exceeds job output budget')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as stream:
            stream.write('lock=' + raw + '\n')
    elif sys.argv[1:] == ['restore']:
        restore(os.environ['MF_STANDALONE_LOCK'], os.environ['MF_LOCK_DIGEST'], path)
    else:
        raise SystemExit('Expected export or restore')
