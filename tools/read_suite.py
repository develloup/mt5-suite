#!/usr/bin/env python3
"""Read runner labels before scheduling manifest-controlled jobs; no ref resolution."""
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import marketforge as mf


def configuration(path):
    value=mf.validate(mf.read(path))
    return {k:value['build'][k] for k in ('linux_runner','windows_runner','tool_python')}


if __name__=='__main__':
    result=configuration(os.environ.get('MF_MANIFEST','suite.json'))
    with Path(os.environ['GITHUB_OUTPUT']).open('a',encoding='utf-8') as stream:
        for key,value in result.items():stream.write(key+'='+value+'\n')
