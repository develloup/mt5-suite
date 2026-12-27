[CmdletBinding()]
param(
  [ValidateSet('Probe','Setup','Terminal','Doctor')][string]$Mode='Probe',
  [string]$Root='',
  [string]$Python='',
  [string]$DataRoot='',
  [switch]$InstallPython,
  [switch]$Check,
  [switch]$Developer,
  [ValidateSet('base','full')][string]$Profile='base'
)
$ErrorActionPreference='Stop'
# Resolve the script location after parameter binding (Windows PowerShell 5.1).
if ([string]::IsNullOrWhiteSpace($Root)) {
  $Root=Split-Path -Parent $PSScriptRoot
}
$Root=(Resolve-Path -LiteralPath $Root).Path
$config=Get-Content -Raw -LiteralPath (Join-Path $Root 'python\distribution.json') | ConvertFrom-Json
if ($DataRoot) { $env:MARKETFORGE_HOME=$DataRoot }
# UTF-8 is explicit for native Python output, including non-ASCII user paths.
$originalEncoding=[Console]::OutputEncoding
$utf8=New-Object System.Text.UTF8Encoding $false
[Console]::OutputEncoding=$utf8
$OutputEncoding=$utf8
# No embedded double quotes: also safe with Windows PowerShell 5.1 argument passing.
$probe=@'
import json,sys,struct,sysconfig,platform; print(json.dumps(dict(path=sys.executable,version=str(sys.version_info.major)+'.'+str(sys.version_info.minor),bits=struct.calcsize('P')*8,cpython=sys.implementation.name=='cpython',architecture=platform.machine().lower(),free_threaded=bool(sysconfig.get_config_var('Py_GIL_DISABLED')))))
'@

# Prevent both launcher generations from implicitly installing during detection.
$env:PYTHON_MANAGER_AUTOMATIC_INSTALL='false'
Remove-Item Env:PYLAUNCHER_ALLOW_INSTALL -ErrorAction SilentlyContinue
function Test-Python([string]$Executable,[string[]]$Prefix=@()) {
  try {
    $text=& $Executable @Prefix -X utf8 -I -c $probe 2>$null
    if ($LASTEXITCODE -ne 0) { return $null }
    $value=($text -join "`n") | ConvertFrom-Json
    if ($value.bits -eq 64 -and $value.architecture -in @('amd64','x86_64') -and $value.cpython -and !$value.free_threaded -and $value.version -in $config.supported_versions) { return $value.path }
  } catch { }
  return $null
}
function Find-Python {
  if ($Python) {
    $result=Test-Python $Python
    if (!$result) { throw "The requested Python is not supported: $Python" }
    return $result
  }
  foreach ($minor in @($config.supported_versions)[($config.supported_versions.Count-1)..0]) {
    foreach ($hive in @('HKCU','HKLM')) {
      $registry="${hive}:\Software\Python\PythonCore\${minor}\InstallPath"
      if (Test-Path -LiteralPath $registry) {
        $values=Get-ItemProperty -LiteralPath $registry
        $candidate=$values.ExecutablePath
        if (!$candidate) {
          $base=(Get-Item -LiteralPath $registry).GetValue('')
          if ($base) { $candidate=Join-Path $base 'python.exe' }
        }
        $result=Test-Python $candidate
        if ($result) { return $result }
      }
    }
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
      $result=Test-Python 'py.exe' @("-$minor")
      if ($result) { return $result }
    }
  }
  foreach ($name in @('python.exe','python3.exe')) {
    $command=Get-Command $name -ErrorAction SilentlyContinue
    if ($command -and $command.Source -notlike '*\WindowsApps\*') {
      $result=Test-Python $command.Source
      if ($result) { return $result }
    }
  }
  return $null
}
try {
  if ($InstallPython -and $Mode -in @('Doctor','Terminal')) { throw 'This mode never installs Python.' }
  $selected=Find-Python
  if (!$selected -and $InstallPython -and $Mode -in @('Setup','Probe')) {
    $winget=Get-Command winget.exe -ErrorAction SilentlyContinue
    if (!$winget) { throw 'No supported Python found and winget is unavailable. Install 64-bit Python 3.12-3.14 from python.org, then restart Setup.' }
    & $winget.Source install --id $config.windows_python_id --exact --source winget --scope user --architecture x64 --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
    if ($LASTEXITCODE -ne 0) { throw "Python installation failed (winget exit $LASTEXITCODE)" }
    $selected=Find-Python
  }
  if (!$selected) { throw ('Install standard 64-bit CPython '+($config.supported_versions -join ', ')+', or select optional Python installation in Setup.') }
  if ($Mode -eq 'Probe') { Write-Output $selected; exit 0 }
  if ($Mode -eq 'Doctor') {
    & $selected -X utf8 -I (Join-Path $Root 'python\setup.py') --root $Root doctor
    exit $LASTEXITCODE
  }
  if ($Mode -eq 'Terminal') {
    $arguments=@('terminal')
    if ($Check) { $arguments+='--check' }
    if ($Developer) { $arguments+='--developer' }
    & $selected -X utf8 -I (Join-Path $Root 'python\setup.py') --root $Root @arguments
    exit $LASTEXITCODE
  }
  & $selected -X utf8 -I (Join-Path $Root 'python\setup.py') --root $Root setup --profile $Profile
  exit $LASTEXITCODE
} catch {
  Write-Error $_ -ErrorAction Continue
  exit 1
} finally {
  [Console]::OutputEncoding=$originalEncoding
}
