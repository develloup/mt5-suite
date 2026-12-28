# Updating and uninstalling

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The Suite's installed program files and user workspace are separate.
Preserve existing data, configuration and compatible modules when updating
to another release. Before migrating or removing anything, determine the
actual paths using `mt5sim-cpp --marketforge-paths`.

## Before an upgrade

1. Stop all running Suite applications and processing jobs.
2. Record the installed version, actual workspace, Python profile and SDK
   used to build your modules.
3. Back up files that cannot be reproduced: configurations, user models and
   definitions, EA and indicator sources, reports and historical provider
   data. For a live store/catalog backup, stop writers first and retain its
   complete consistent directory.
4. Read the target release notes, license notices and data/model/ABI
   compatibility information.
5. Verify the target release assets.

The program-version upgrade and the storage-format migration are distinct.
MarketStore is the prepared storage introduced in the v1.1.0 handbook. If
you participated in prior format development or have an incompatible legacy
store, preserve it and rebuild from authorized native data in a new directory
according to the [MarketStore recovery guide](../market-data/maintenance.md). Do not delete the only copy of historical data.

## Linux

Install the verified target .deb using APT, for example use the v1.1.0 file
for a fresh or repeated installation:

```bash
sudo apt install ./marketforge-suite_1.1.0_amd64.deb
```

An installed application uses the packaged binaries in
`/usr/lib/marketforge`. User files belong to the separate managed workspace.
Do not manually replace the symlink targets, runtime libraries or private
Node executable.

Re-run `marketforge-python-setup --profile base` (or the profile you use)
as your normal user for the target installation. Confirm the reported
release and run [installation verification](verification.md) again.

## Windows

Use the target release installer. Select the intended data directory
explicitly and review its program-removal choices when upgrading from
an earlier version. Data root selection does not copy existing files.
Existing program files may be replaced or an older installed version
removed according to the installer workflow; check its current prompts.

Run **Python einrichten** for the selected release if using Python tools,
then open that version's MarketForge Terminal. Do not reuse a mismatched
previous environment. The managed launcher verifies the installation
and release identity.

When developing native plugins, use the corresponding SDK and verify or
rebuild modules as required by the released ABI. Also ensure that model
artifacts match the selected inference backend and compatible format.

## Uninstalling the application

### Linux

```bash
sudo apt remove marketforge-suite
```

### Windows

Use the version's **Deinstallieren** Start Menu shortcut or Windows
Installed Apps. With the default v1.1.0 installation the per-user
uninstaller is `%LOCALAPPDATA%\Programs\MarketForge\v1.1.0\Uninstall.exe`.

Remove only the intended software version. The user workspace and
program payload serve different purposes, and the managed design preserves
user data independently of application replacement. Back up your workspace
beforehand and verify its retained contents after uninstalling.

### User-data cleanup

An application uninstall is not an instruction to erase all historical data,
reports, local models or research files. Remove disposable virtual
environments or outputs only after identifying them and ensuring they are
no longer required. Never automatically delete the workspace or use a
recursive removal command just to repair a failed setup.

## After reinstalling

Check `mt5sim-cpp --version` and `--marketforge-paths`, configure the
required Python profile, run doctor and verify the data store before
repeating a known backtest. New installations can share compatible user data,
but their versioned program and environment identities must remain distinct.
