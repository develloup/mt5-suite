# Installation and system requirements

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

MarketForge Suite v1.1.0 is distributed as a native application with an
optional managed Python toolchain for Linux and Windows. Select the installer,
not a repository source archive, for ordinary use.

## Release downloads

Open the [v1.1.0 release](https://github.com/develloup/mt5-suite/releases/tag/v1.1.0)
and select the file for your platform.

| Platform | Installer asset |
| --- | --- |
| Ubuntu-compatible Linux, x86-64 | `marketforge-suite_1.1.0_amd64.deb` |
| Windows, x64 | `marketforge-v1.1.0-windows-x64-setup.exe` |

If developing native plugins independently of the installed Suite, the
standalone SDK archives are named:

| Platform | SDK asset |
| --- | --- |
| Linux | `marketforge-v1.1.0-sdk-linux-x64-all-backends.zip` |
| Windows | `marketforge-v1.1.0-sdk-windows-x64-all-backends.zip` |

Install the matching release and architecture; do not combine release
candidate assets, binaries and SDK headers from different versions.
The release's asset list and checksums are authoritative.

## Requirements

| Requirement | Native simulator | Python tools |
| --- | --- | --- |
| 64-bit supported operating system | Required | Required |
| Linux native libraries and Qt runtime | Installed by the package and its system dependencies | GUI tools additionally use PyQt6 in the Python environment |
| Python | Not needed for native simulator execution | Standard supported 64-bit CPython |
| Internet access | Not required for replay of existing local data | Normally needed for environment setup and network data acquisition |
| Free workspace storage | Depends on the data interval and generated reports | Also needs space for Python dependencies and resulting datasets/models |
| C++ compiler, CMake and Ninja | Not needed to run distributed binaries | Needed only for relevant native development tasks |

The Linux package is built for the Ubuntu 24.04 x86-64 environment and
requires glibc 2.39 or newer, libstdc++ and the Qt platform dependencies
declared by the package. This does not imply compatibility with arbitrary
Linux distributions. A graphical desktop session is needed to use the GUI.

On Windows the Suite uses a per-user x64 installation and supplies its native
runtime dependencies. Use a standard x64 Windows environment compatible with
the release. A compiler is unnecessary unless building your own native
modules.

Python 3.12 is the recommended starting point. The v1.1.0 packaging
configuration supports standard 64-bit CPython 3.12, 3.13 and 3.14; the
installer uses its validated version/profile inventory. If a Python build is
not in that inventory (including a free-threaded or non-x64 interpreter on
Windows), select a supported interpreter. Do not mix unrelated Python
environments with the managed setup.

## Verify the download before installing

Compare the local SHA-256 digest with the digest published for the exact
asset on the release page or its release evidence. Calculate it on Linux:

```bash
sha256sum marketforge-suite_1.1.0_amd64.deb
```

On Windows, in PowerShell in the download directory:

```powershell
Get-FileHash .\marketforge-v1.1.0-windows-x64-setup.exe -Algorithm SHA256
```

A calculated digest is useful only when compared with a trusted expected
value. Do not proceed if the download differs from the release digest.
Follow the operating system's trust and application-verification prompts;
do not disable protection to install an unverified binary.

## Choose the installation path

- [Linux installation](installation-linux.md)
- [Windows installation](installation-windows.md)
- [Managed Python setup](python-environment.md)

The SDK development workflow is covered separately in
[EA & Indicator Development](../sdk/index.md).
