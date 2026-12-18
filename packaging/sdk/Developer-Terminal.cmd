@echo off
setlocal DisableDelayedExpansion
set "MARKETFORGE_SDK_ROOT=%~dp0"
if not defined MARKETFORGE_HOME set "MARKETFORGE_HOME=%LOCALAPPDATA%\MarketForge"
set "MT5_ROOT=%MARKETFORGE_HOME%"
set "MT5_STORE=%MARKETFORGE_HOME%\MarketData"
set "MT5_MODELS_ROOT=%MARKETFORGE_HOME%\Models"
set "MT5_PROJECTS="
set "MF_VS="
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" goto missing
for /f "usebackq delims=" %%V in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "MF_VS=%%V"
if not defined MF_VS goto missing
call "%MF_VS%\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64
if errorlevel 1 goto missing
set "PATH=%MARKETFORGE_SDK_ROOT%bin;%MARKETFORGE_SDK_ROOT%dependencies\bin;%PATH%"
set "CMAKE_PREFIX_PATH=%MARKETFORGE_SDK_ROOT%;%MARKETFORGE_SDK_ROOT%dependencies"
set /p MF_VERSION=<"%MARKETFORGE_SDK_ROOT%VERSION"
if not exist "%MARKETFORGE_HOME%\Projects\%MF_VERSION%" mkdir "%MARKETFORGE_HOME%\Projects\%MF_VERSION%"
cd /d "%MARKETFORGE_HOME%\Projects\%MF_VERSION%"
echo MarketForge SDK %MF_VERSION% ^| MSVC x64
cmd.exe /d /k
exit /b %errorlevel%
:missing
echo Visual Studio 2022 or compatible Build Tools with Desktop development with C++ is required. 1>&2
pause
exit /b 1
