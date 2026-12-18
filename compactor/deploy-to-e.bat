@echo off
REM ============================================================================
REM deploy-to-e.bat - deploy the compactor project to the E: drive
REM
REM Usage:
REM   * Double-click this file, or run it from Command Prompt:
REM         deploy-to-e.bat
REM   * Custom destination - set the DEST_PATH environment variable first:
REM         set DEST_PATH=E:\custom
REM         deploy-to-e.bat
REM     DEST_PATH overrides the default destination E:\compactor.
REM
REM What it does:
REM   1. Safety guards BEFORE any deletion: refuses to run if the destination
REM      resolves to this source folder (the source tree is never removed).
REM      Then a guarded refresh: if the destination exists AND carries a
REM      compactor-deploy marker (pyproject.toml or a compactor subfolder), it
REM      is removed first; if it exists without a marker, a warning is printed
REM      and files are copied OVER it without deleting.
REM   2. robocopy /E of this project to the destination, excluding the .venv,
REM      .planning, .gsd, .claude and .pytest_cache directories, any
REM      __pycache__ directory at any depth, the audit.jsonl runtime artifact,
REM      and this script itself (a deploy does not carry its own script).
REM   3. Bundle the sibling MonitorAppweb Python source (the MonitorApp
REM      package directory plus pyproject.toml) into the destination under
REM      MonitorAppweb\ so the compactor's MonitorApp.grouping /
REM      MonitorApp.config imports resolve on the Linux target with no
REM      sibling repo present.
REM   4. Post-deploy verification, then Linux next steps.
REM ============================================================================

setlocal
cd /d "%~dp0"

REM --- Resolve paths ----------------------------------------------------------
REM %~dp0 already ends with a backslash - never append another one to SRC.
set "SRC=%~dp0"
set "DST=E:\compactor"
if not "%DEST_PATH%"=="" set "DST=%DEST_PATH%"

REM Normalize source and destination to fully-qualified paths with any trailing
REM backslash stripped, so the source==destination comparison is exact.
REM cmd IF string comparison is case-insensitive, as required.
for %%I in ("%SRC%") do set "SRC_N=%%~fI"
for %%I in ("%DST%") do set "DST_N=%%~fI"
if "%SRC_N:~-1%"=="\" set "SRC_N=%SRC_N:~0,-1%"
if "%DST_N:~-1%"=="\" set "DST_N=%DST_N:~0,-1%"

REM --- Safety guards BEFORE any deletion ---------------------------------------
if /I "%SRC_N%"=="%DST_N%" echo [FAIL] Destination "%DST%" resolves to this source folder "%SRC%".
if /I "%SRC_N%"=="%DST_N%" echo [FAIL] Refusing to run - the source tree must never be removed.
if /I "%SRC_N%"=="%DST_N%" exit /b 1

set "DST_EXISTS=0"
if exist "%DST_N%" set "DST_EXISTS=1"
set "IS_DEPLOY=0"
if exist "%DST_N%\pyproject.toml" set "IS_DEPLOY=1"
if exist "%DST_N%\compactor" set "IS_DEPLOY=1"

if "%DST_EXISTS%"=="1" if "%IS_DEPLOY%"=="1" echo [INFO] Guarded refresh: removing previous compactor deploy "%DST_N%" ...
if "%DST_EXISTS%"=="1" if "%IS_DEPLOY%"=="1" rd /s /q "%DST_N%"
if "%DST_EXISTS%"=="1" if "%IS_DEPLOY%"=="0" echo [WARN] "%DST_N%" exists but does NOT look like a compactor deploy.
if "%DST_EXISTS%"=="1" if "%IS_DEPLOY%"=="0" echo [WARN] Copying OVER it without deleting existing contents.
if "%DST_EXISTS%"=="0" echo [INFO] Creating destination "%DST_N%" ...
mkdir "%DST_N%" 2>nul

REM --- Copy the project ---------------------------------------------------------
REM Bare-name /XD entries exclude directories with that name at ANY depth;
REM bare-name /XF entries exclude files with that name at ANY depth.
robocopy "%SRC_N%" "%DST_N%" /E /XD .venv .planning .gsd .claude .pytest_cache __pycache__ /XF audit.jsonl deploy-to-e.bat
set "RC1=%ERRORLEVEL%"
if %RC1% GEQ 8 echo [FAIL] Project copy failed - robocopy exit code %RC1% - deployment aborted.
if %RC1% GEQ 8 exit /b 1
echo [INFO] Project copy complete (robocopy rc=%RC1%; 0-7 are success variants).

REM --- Bundle the sibling MonitorAppweb Python source ---------------------------
REM REQUIRED: compactor\grouping.py hard-imports MonitorApp.grouping and
REM MonitorApp.config; MonitorAppweb is not on any package index and the Linux
REM target has no other copy. Only the MonitorApp package dir and pyproject.toml
REM are bundled - never tests\, build\, egg-info, images, or deploy scripts.
set "MAW_SRC=%SRC_N%\..\MonitorAppweb"
set "MAW_OK=1"
if not exist "%MAW_SRC%\pyproject.toml" set "MAW_OK=0"
if not exist "%MAW_SRC%\MonitorApp" set "MAW_OK=0"
if "%MAW_OK%"=="0" echo [FAIL] Sibling MonitorAppweb source missing or incomplete: "%MAW_SRC%"
if "%MAW_OK%"=="0" echo [FAIL] Expected pyproject.toml and the MonitorApp package directory there.
if "%MAW_OK%"=="0" echo [FAIL] The compactor hard-imports MonitorApp.grouping - deployment would be non-functional.
if "%MAW_OK%"=="0" exit /b 1

echo [INFO] Bundling MonitorAppweb source into "%DST_N%\MonitorAppweb" ...
robocopy "%MAW_SRC%\MonitorApp" "%DST_N%\MonitorAppweb\MonitorApp" /E /XD __pycache__ /XF *.pyc
set "RC2=%ERRORLEVEL%"
if %RC2% GEQ 8 echo [FAIL] MonitorAppweb bundle copy failed - robocopy exit code %RC2%.
if %RC2% GEQ 8 exit /b 1
copy /y "%MAW_SRC%\pyproject.toml" "%DST_N%\MonitorAppweb\pyproject.toml" >nul
set "RC3=%ERRORLEVEL%"
if not "%RC3%"=="0" echo [FAIL] Could not copy MonitorAppweb pyproject.toml to the destination.
if not "%RC3%"=="0" exit /b 1

REM --- Remove any surviving __pycache__ directories at any depth -----------------
REM Enumerate with dir /s /b /ad, which yields only EXISTING directories, and
REM suppress the "File Not Found" case when there are none. NOTE: do NOT use
REM 'for /d /r ... in (__pycache__)' here - in a batch file it yields a
REM candidate <every-visited-directory>\__pycache__ WITHOUT checking existence,
REM so rd /s /q errors once per visited directory even when nothing matches.
for /f "delims=" %%D in ('dir /s /b /ad "%DST_N%\__pycache__" 2^>nul') do rd /s /q "%%D"

REM --- Post-deploy verification ---------------------------------------------------
set "VOK=1"
if not exist "%DST_N%\compactor\cli.py" set "VOK=0"
if not exist "%DST_N%\run-compactor.sh" set "VOK=0"
if not exist "%DST_N%\MonitorAppweb\pyproject.toml" set "VOK=0"
if not exist "%DST_N%\MonitorAppweb\MonitorApp\grouping.py" set "VOK=0"
if "%VOK%"=="0" echo [FAIL] Post-deploy verification failed - required file missing under "%DST_N%".
if "%VOK%"=="0" echo [FAIL] Expected compactor\cli.py, run-compactor.sh, MonitorAppweb\pyproject.toml, MonitorAppweb\MonitorApp\grouping.py.
if "%VOK%"=="0" exit /b 1

echo.
echo [OK] Compactor deployed to "%DST_N%"
echo.
echo Linux next steps:
echo   1. Copy this folder to the Ubuntu machine as ~/Downloads/AnimalDetector/Compactor
echo      - the Events folder is the sibling ~/Downloads/AnimalDetector/Events
echo   2. chmod +x run-compactor.sh  - the execute bit is lost crossing Windows to Linux
echo   3. ./run-compactor.sh         - or: bash run-compactor.sh
echo      Dry-run is the default - add --apply to cull/rename for real - opt-in only - SAFE-01
echo   4. First run bootstraps a Python venv and pip-installs the bundled source - needs network.
echo.
endlocal
exit /b 0
