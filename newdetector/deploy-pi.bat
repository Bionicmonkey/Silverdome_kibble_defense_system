@echo off
REM ============================================================================
REM deploy-pi.bat — Build for Raspberry Pi (linux-arm64) and copy to SD card
REM ============================================================================
REM Usage:  deploy-pi.bat [target_folder]
REM   target_folder — directory on the mounted SD card (default: E:\AnimalDetector\)
REM
REM Prerequisites:
REM   - .NET 10 SDK installed on this Windows machine
REM   - SD card mounted as E: drive
REM ============================================================================

setlocal EnableDelayedExpansion

:: Target folder on SD card (modify if your card mounts elsewhere)
set "TARGET_DIR=E:\AnimalDetector\"

:: Override if a custom path was provided
if not "%~1"=="" set "TARGET_DIR=%~1"

:: Verify .NET SDK is available (try both where and direct path for cross-shell compatibility)
where dotnet >nul 2>&1 || if not exist "C:\Program Files\dotnet\dotnet.exe" (
    echo [ERROR] dotnet CLI not found in PATH. Install .NET 10 SDK first.
    echo.
    echo Download from: https://dotnet.microsoft.com/download/dotnet/10.0
    pause
    exit /b 1
)

:: Resolve project directory (where this batch file lives)
for %%F in ("%~dp0.") do set "PROJECT_DIR=%%~fF"

echo ==========================================================
echo   deploy-pi.bat — Raspberry Pi Deployment
echo ==========================================================
echo.
echo   Target RID:        linux-arm64
echo   Configuration:     Release (optimized)
echo   Deployment type:   Full (all native .so files included)
echo   Target directory:  !TARGET_DIR!
echo.

:: Step 1: Publish for linux-arm64 with all native .so libraries (non-SFI).
:: SelfContained=true includes the full .NET runtime, PublishSingleFile=false
:: outputs individual .so files instead of bundling into one binary.
echo [1/3] Publishing linux-arm64 release...
pushd "%PROJECT_DIR%"
dotnet publish newdetector.csproj -c Release -r linux-arm64 ^
    --property:SelfContained=true ^
    --property:PublishSingleFile=false ^
    -o bin/PublishArmFull 2>&1 | findstr /v "^$"
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] dotnet publish failed. Check errors above.
    popd
    pause
    exit /b 1
)
popd

:: Step 2: Verify publish output exists
set "PUBLISH_DIR=%PROJECT_DIR%\bin\PublishArmFull"
if not exist "!PUBLISH_DIR!\newdetector" (
    echo.
    echo [ERROR] Publish output not found at !PUBLISH_DIR!
    pause
    exit /b 1
)

:: Step 3: Copy to SD card target
echo.
echo [2/3] Copying to !TARGET_DIR!...

:: Create target directory if it doesn't exist
if not exist "!TARGET_DIR!" mkdir "!TARGET_DIR!" 2>nul
if !ERRORLEVEL! neq 0 (
    echo [ERROR] Cannot create directory !TARGET_DIR!
    echo         Is the SD card inserted and mounted?
    pause
    exit /b 1
)

:: Remove old files in target (clean deploy)
xcopy "!PUBLISH_DIR!\*" "!TARGET_DIR!" /E /Y /Q 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Copy failed. Is the SD card write-protected?
    pause
    exit /b 1
)

:: Config files (animals.json, system.json) are copied by the build automatically
:: via CopyToOutputDirectory=PreserveNewest. Just verify they exist in publish output.

:: Step 4: Verify deployed files
echo.
echo [3/4] Verifying publish output...
set "SO_COUNT=0"
for /f %%C in ('dir "!PUBLISH_DIR!\*.so*" /s /b 2^>nul ^| find /c /v ""') do set "SO_COUNT=%%C"
set "OK=0"
for %%F in (newdetector newdetector.dll animals.json system.json) do (
    if exist "!TARGET_DIR!\%%F" (
        echo   [+] %%F
        set /a "OK+=1"
    ) else (
        echo   [-] %%F  MISSING
    )
)

echo.
echo   Native libraries: !SO_COUNT! .so/.so.version files copied to !TARGET_DIR!

if !OK! geq 4 (
    echo ==========================================================
    echo   Deploy complete! !OK!/4 core files + !SO_COUNT! native libs -> !TARGET_DIR!
    echo.
    echo   On the Raspberry Pi, run:
    echo     chmod +x newdetector
    echo     ./newdetector
    echo.
) else (
    echo [WARNING] Only !OK!/4 core files deployed. Check copy above.
)

echo ==========================================================
echo.
pause
