@echo off
setlocal

if "%~1"=="" goto usage
if "%~2"=="" goto usage
if not "%~3"=="" goto usage

set "language=%~1"
set "qt_tools=%~2"
set "source=%~dp0..\OBodyConfigMerger.py"
set "catalog=%~dp0OBodyConfigMerger_%language%.ts"

if not exist "%qt_tools%\lupdate.exe" (
    >&2 echo Error: lupdate.exe not found in "%qt_tools%".
    exit /b 1
)
if not exist "%source%" (
    >&2 echo Error: plugin source not found at "%source%".
    exit /b 1
)

"%qt_tools%\lupdate.exe" -tr-function-alias "tr+=__tr" -target-language "%language%" "%source%" -ts "%catalog%"
exit /b %errorlevel%

:usage
>&2 echo Usage: create_ts.bat language "path\to\Qt\bin"
exit /b 2
