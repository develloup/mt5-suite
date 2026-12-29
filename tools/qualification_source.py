"""Fetch an exact Git blob for a component-owned qualification recipe."""
import base64
import hashlib
from pathlib import Path

import marketforge as mf


def fetch_blob(repository, commit, path, *, loader=mf.gh_json):
    if not mf.SHA.fullmatch(commit):
        raise ValueError('Qualification source requires a pinned commit')
    result=loader([f'repos/{repository}/contents/{path}?ref={commit}'])
    if result.get('type')!='file' or result.get('path')!=path or result.get('encoding')!='base64':
        raise ValueError('Invalid pinned qualification source')
    data=base64.b64decode(result['content'].replace("\n", ""), validate=True)
    digest=hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
    if result.get('sha')!=digest:
        raise ValueError('Pinned qualification source blob checksum mismatch')
    return data,digest


def fetch_source(repository, commit, path, output, *, loader=mf.gh_json):
    data,digest=fetch_blob(repository,commit,path,loader=loader)
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(data)
    print(f'Qualification source: {repository}@{commit}:{path} ({digest})',flush=True)
    return True
