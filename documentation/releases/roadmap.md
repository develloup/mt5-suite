# Release policy

## Choose a stable distribution

Use the [latest published stable GitHub Release](https://github.com/develloup/mt5-suite/releases/latest)
for regular use. A release candidate is intended for validation before a
stable distribution and is not the basis for this handbook. Use the exact
asset, component and compatibility information attached to the selected
stable release.

The documentation site describes one exact release, identified in
[Release scope](../release-scope.md) and the site header. The website is
updated after release review. A development branch or a newly published
release does not automatically change the content of an already deployed
handbook.

## Upgrading

Review the release notes, artifact/license information and migration
requirements before replacing an installation. Preserve user data and
definitions independently of application binaries. Check the target
release's native SDK, storage, model and language compatibility rather
than assuming compatibility merely from its version number.

See [updating and uninstalling](../getting-started/maintenance.md).
Verify the installed version and use the corresponding SDK/managed
environment before comparing results with a prior run.

## Upcoming work and feedback

The public [issue tracker](https://github.com/develloup/mt5-suite/issues)
and [milestones](https://github.com/develloup/mt5-suite/milestones)
may describe prospective work. Items there are not assertions of
functionality in the stable release. For a reproducible problem while using
the current tools, follow the [issue reporting guide](../troubleshooting/reporting.md).
