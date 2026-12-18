# Run from the extracted versioned Windows SDK; no administrator or Python.
[CmdletBinding()]
param()
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $PSScriptRoot).Path
$identity=Get-Content -Raw -LiteralPath (Join-Path $root 'marketforge-sdk.json') | ConvertFrom-Json
if ($identity.platform -ne 'windows' -or $identity.version -notmatch '^v\d+\.\d+\.\d+(-rc\d+)?$') {
    throw 'Not a versioned Windows MarketForge SDK'
}
$user=if ($env:MARKETFORGE_HOME) { $env:MARKETFORGE_HOME } else { Join-Path $env:LOCALAPPDATA 'MarketForge' }
if (![System.IO.Path]::IsPathRooted($user)) { throw 'MARKETFORGE_HOME must be absolute' }
$project=Join-Path $user ('Projects\'+$identity.version)
if (!(Test-Path -LiteralPath $project)) {
    New-Item -ItemType Directory -Path $project | Out-Null
}
$examples=Join-Path $project 'Examples'
if (!(Test-Path -LiteralPath $examples)) {
    Copy-Item -LiteralPath (Join-Path $root 'examples') -Destination $examples -Recurse
}
$menu=Join-Path ([Environment]::GetFolderPath('Programs')) ('MarketForge '+$identity.version)
New-Item -ItemType Directory -Force -Path $menu | Out-Null
$shell=New-Object -ComObject WScript.Shell
$shortcut=$shell.CreateShortcut((Join-Path $menu 'MarketForge Developer Terminal.lnk'))
$shortcut.TargetPath=Join-Path $root 'Developer-Terminal.cmd'
$shortcut.WorkingDirectory=$project
$shortcut.IconLocation="$env:SystemRoot\System32\cmd.exe,0"
$shortcut.Save()
Write-Output "SDK: $root"
Write-Output "Examples: $examples"
