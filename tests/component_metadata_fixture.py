"""Synthetic component requirements for offline Suite contract tests."""

import json

TEST_VERSION = '7.8.9'


def metadata_loader(mf, manifest, version=TEST_VERSION):
    names = {manifest['components'][key]['repository']: name
             for key, name in mf.PYTHON_COMPONENTS.items()}
    common = manifest['components']['common_py']['repository']

    def load(repository, commit):
        raw = (f'[project]\nname="{names[repository]}"\nrequires-python=">=3.12"\n'
               '[project.optional-dependencies]\nfull=[]\n')
        if repository == common:
            raw += ('[tool.marketforge.external-runtime.dukascopy]\n'
                    'commands=["node", "npm", "npx"]\n'
                    f'package="dukascopy-node@{version}"\n')
        return raw.encode()
    return load


def workspace_source(mf):
    # This fixture represents a pre-existing compatible workspace contract,
    # not the current Common checkout. Extension/rename tests use other values.
    legacy = mf.workspace.LEGACY_LAYOUT
    return json.dumps({'names': legacy['names'],
                       'workspace_directories': legacy['directories'],
                       'workspace_environment': legacy['environment']}).encode()


def workspace_loader(mf):
    return lambda repository, commit: workspace_source(mf)


def freeze_with_runtime(mf, manifest, suite_commit, resolver, version=TEST_VERSION):
    return mf.freeze(manifest, suite_commit, resolver, metadata_loader(mf, manifest, version),
                     workspace_loader=workspace_loader(mf))
