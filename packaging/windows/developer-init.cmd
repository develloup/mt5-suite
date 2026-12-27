@echo off
rem Called inside the already activated MarketForge terminal, not a child shell.
rem Re-discover MSVC on every launch; no registry or global PATH writes.
set "MF_MSVC_READY="
set "MF_SELECTED_VENV=%VIRTUAL_ENV%"
set "MF_SELECTED_BIN=%~dp0"
set "MF_VS="
set "MF_VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%MF_VSWHERE%" goto missing
for /f "usebackq delims=" %%V in (`"%MF_VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "MF_VS=%%V"
if not defined MF_VS goto missing
if not exist "%MF_VS%\Common7\Tools\VsDevCmd.bat" goto missing
call "%MF_VS%\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64
if errorlevel 1 goto missing
rem Preserve the selected Python ahead of any compiler-provided Python.
call :restore_marketforge_path
echo MarketForge SDK: %MARKETFORGE_SDK_ROOT%
where cl.exe >nul 2>&1 || goto missing
set "MF_MSVC_READY=1"
where cl.exe
where cmake.exe 2>nul || echo CMake is missing.
where ninja.exe 2>nul || echo Ninja is missing.
exit /b 0
:missing
call :restore_marketforge_path
set "MF_MSVC_READY="
echo MSVC x64 is unavailable. Install Visual Studio 2022 or compatible Build Tools with Desktop development with C++.
echo Restart this terminal after installation. MarketForge SDK remains installed.
exit /b 0

:restore_marketforge_path
if not defined MF_SELECTED_VENV exit /b 0
set "VIRTUAL_ENV=%MF_SELECTED_VENV%"
set "PATH=%VIRTUAL_ENV%\Scripts;%MF_SELECTED_BIN%;%PATH%"
set "PROMPT=(MarketForge) $P$G"
set "MF_SELECTED_VENV="
set "MF_SELECTED_BIN="
exit /b 0
