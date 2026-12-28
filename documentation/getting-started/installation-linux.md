# Linux installation

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The Linux distribution is a Debian-format package for the supported
Ubuntu-compatible x86-64 runtime. Use your normal user account for setting up
and running the tools; administrator privileges are used only for system
package installation.

## 1. Install the native application

Change to the directory containing the verified release asset:

```bash
cd ~/Downloads
sudo apt install ./marketforge-suite_1.1.0_amd64.deb
```

Using APT allows the package manager to resolve required system libraries.
Fix any reported dependency problem before continuing. The installed package
name is `marketforge-suite`.

For an intentionally native-only installation, prevent installation of
recommended packages:

```bash
sudo apt install --no-install-recommends ./marketforge-suite_1.1.0_amd64.deb
```

This still installs the required native dependencies. It does not remove a
Python interpreter already on the system, and it does not prevent Python
setup later.

## 2. Inspect the installation

```bash
dpkg-query -W marketforge-suite
mt5sim-cpp --version
mt5sim-cpp --marketforge-paths
```

The package-manager version should be `1.1.0` and the Suite runtime version
should correspond to `v1.1.0`. The path diagnostic reports the actual
workspace and bundled component directories.

| Location | Purpose |
| --- | --- |
| `/usr/bin` | Public commands and launchers |
| `/usr/lib/marketforge` | Installed native, Qt and Python setup payload |
| `~/.marketforge` | Default per-user data and runtime directory |
| `/usr/share/applications` | Registered desktop applications |

The native executable launchers preserve the installed relative library
and Qt lookup paths. Use the supplied launchers instead of copying
executables out of the installation directory.

## 3. Launch the native simulator

From the desktop application menu, select **MarketForge Simulator**.

Alternatively:

```bash
mt5sim-gui
```

The simulator can start without a configured Python environment. Its user
directory is initialized as needed, but no historical market data is
downloaded at launch. An empty initial instrument or chart selection is not
proof that installation failed.

## 4. Set up Python tools

For the data manager, download/conversion CLI, research, training and
workflow engines, ensure that a supported CPython interpreter and its venv
module are installed. For the standard Ubuntu Python installation:

```bash
sudo apt install python3 python3-venv
```

Then run the Suite's environment setup **without sudo**:

```bash
marketforge-python-setup --profile base
marketforge-python-doctor
```

This creates or selects a version-specific managed environment. See
[Python environment](python-environment.md) for the full profile and
the application-scoped terminal.

## 5. Start the tools

| Application | Launch |
| --- | --- |
| MarketForge Simulator | `mt5sim-gui` or desktop menu |
| MarketForge Data Manager | `mt5-data-manager` or desktop menu after Python setup |
| MarketForge Terminal | `marketforge-terminal` or desktop menu |

When starting a new shell for a longer command-line workflow, use
MarketForge Terminal rather than manually activating an old development
virtual environment.
