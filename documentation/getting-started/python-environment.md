# Managed Python environment

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The Suite ships its own compatible Python distributions and creates a
per-user virtual environment for using them. It does not require the user to
clone all source repositories or maintain a development venv.

## Supported profiles

| Profile | Purpose |
| --- | --- |
| `base` | All five first-party packages with their mandatory dependency contracts |
| `full` | The same packages with explicitly declared full-profile extras |

Start with `base`. Both profiles include Common, Models, Pipeline, Research
and Orchestrator. Full is not a synonym for every development or optional
provider dependency; explicit provider extras such as MetaTrader and HistData
may have additional requirements. The commands for those providers remain
part of the tool inventory.

The installer contains the first-party wheels and validated dependency
information. Third-party Python wheels may still need to be fetched from
package indexes during setup. In particular, model libraries can require
substantial download and disk space. CPU PyTorch is selected where required
by the packaged dependency contract.

## Linux

```bash
marketforge-python-setup --profile base
marketforge-python-doctor
```

To select the full profile instead:

```bash
marketforge-python-setup --profile full
```

Run setup as your normal user, not as root. The Linux launcher finds a
supported installed Python interpreter; its selected version is visible
in the setup/doctor output. Python 3.12 is a recommended starting point.

## Windows

Use **Python einrichten** from the selected version's Start Menu for the
default setup. Alternatively, in an ordinary cmd.exe with the default
installation directory:

```bat
set "MF_BIN=%LOCALAPPDATA%\Programs\MarketForge\v1.1.0\bin"
"%MF_BIN%\marketforge-python-setup.cmd" -Profile base
"%MF_BIN%\marketforge-python-doctor.cmd"
```

Select `-Profile full` for the full profile. If necessary, choose the
explicit interpreter with the supported `-Python` argument, supplying
the absolute path to the compatible python.exe.

## What setup creates

The active environment identity includes the Suite release, source-lock digest,
Python minor version and profile. In a managed workspace it is stored
under:

```text
<user-root>/.venv/<suite-version>-<lock-prefix>/<python-minor>-<profile>/
```

A pointer under `Config/installations/` selects the completed environment
for the matching application installation. Setup reuses a complete matching
environment instead of installing into your system Python. An incomplete or
foreign environment is not silently overwritten.

Successful setup reports `MarketForge Python ready:` followed by the
environment path. Logs are written to `Logs/Python/` under the actual
workspace. Review that log on failure. Do not delete the entire workspace
to repair a virtual environment.

## MarketForge Terminal

Open **MarketForge Terminal** in the application menu or Start Menu.
On Linux it starts Bash; on Windows it starts cmd.exe.

The launched shell:

- Selects the environment validated for the same Suite version and lock.
- Places that environment's commands before the native tools on PATH.
- Sets VIRTUAL_ENV and the managed workspace environment variables.
- Starts in the managed user directory.
- Does not install packages automatically or modify your global environment.

It deliberately removes conflicts from old Python/Conda environments and
foreign development runtime settings. Do not source a different virtual
environment from inside this terminal unless you intend to leave the
managed Suite workflow.

Check the interpreter and available tool versions inside the terminal:

```text
python --version
mt5-convert --version
mt5-data-manager --version
mt5-research --version
mt5-model-check --version
mt5-run-pipeline --version
mt5-orchestrate --version
```

The Python version identifies the interpreter; the tool versions must
correspond to the selected Suite release.

## Node.js and Dukascopy downloads

The managed v1.1.0 installation includes a private Node.js runtime and a
matching Dukascopy downloader for the built-in provider integration.
The downloader uses the installed private runtime; it does not require
installing global npm or adding the bundled Node executable to PATH.

A separate source/development installation is a different environment and
may require Node.js/npm/npx according to its component setup. Do not
substitute that installation for the managed downloader while diagnosing
an installed Suite version.

Provider access requires an appropriate network connection and valid
provider data availability.

Continue with [workspace setup](workspace.md) and
[installation verification](verification.md).
