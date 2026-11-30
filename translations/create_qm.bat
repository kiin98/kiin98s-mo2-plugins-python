@echo off
setlocal

if "%~1"=="" goto usage
if "%~2"=="" goto usage
if not "%~3"=="" goto usage

set "language=%~1"
set "qt_tools=%~2"
set "catalog=%~dp0OBodyConfigMerger_%language%.ts"
set "output=%~dp0OBodyConfigMerger_%language%.qm"

if not exist "%qt_tools%\lrelease.exe" (
    >&2 echo Error: lrelease.exe not found in "%qt_tools%".
    exit /b 1
)
if not exist "%catalog%" (
    >&2 echo Error: translation source not found at "%catalog%".
    exit /b 1
)

"%qt_tools%\lrelease.exe" "%catalog%" -qm "%output%"
exit /b %errorlevel%

:usage
>&2 echo Usage: create_qm.bat language "path\to\Qt\bin"
exit /b 2
