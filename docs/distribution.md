# MarketForge Suite Distribution and Installers

The Suite assembles Linux and Windows distributions from artifacts of the validated Python and C++ builds. Packaging does not rebuild the underlying components. The common version and lock digest are checked before an installer is admitted to a release.

## GUI and Qt runtime

The native simulator GUI depends on Qt and the runtime modules selected by its build. Installer packaging and runtime checks preserve the Qt platform-plugin and shared-library lookup requirements. In headless environments, use the dedicated offscreen tests; a successful C++ compilation alone is insufficient to verify GUI runtime dependencies.

## Windows

The Suite produces a Windows installer containing the validated native executables, libraries and the required installable Python distributions. Version metadata is attached to executables and DLLs, while ABI compatibility remains governed by the individual components. Installation verification checks program launch and required runtime dependencies on a clean Windows runner.

## Linux

The Suite produces an Ubuntu `.deb` from the validated Linux artifacts. Native executable and library paths, Qt dependencies and Python environment setup are verified separately. Installed Python environments use supported Python versions and may need online access to resolve third-party dependencies; the end-user installer is not an entirely offline Python bundle.

## Updating and removing installations

Installer verification covers initial installation, reinstall and uninstall. An upgrade test is performed only when `verification.upgrade_from` identifies a supported previous release. Upgrade behavior must not be inferred from successful fresh installation tests.

## DSL configuration assets

The PISL/ORSL-generated configuration ZIP is a separate release artifact and does not modify the existing installer layout. See [DSL configuration build](dsl-build-and-release.md) for the generated YAML hierarchy and integrity manifest.

## Local validation

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
```

Installer packaging and native runtime verification require the toolchains and environments described in [C++ CI](cpp-build.md) and [Suite verification](verification.md).
