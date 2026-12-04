@echo off
REM ============================================================================
REM compile-debug.bat — Compile for local Windows debugging
REM ============================================================================
REM Usage:  compile-debug.bat
REM   Builds a win-x64 debug binary in bin/Debug/net10.0/win-x64/
REM
REM To run the output:
REM   dotnet run --project newdetector.csproj -c Debug -r win-x64
REM   Or:   .\bin\Debug\net10.0\win-x64\newdetector.dll (requires .NET runtime)
REM ============================================================================

setlocal EnableDelayedExpansion

:: Resolve project directory (where this batch file lives)
for %%F in ("%~dp0.") do set "PROJECT_DIR=%%~fF"

echo ==========================================================
echo   compile-debug.bat — Local Windows Debug Build
echo ==========================================================
echo.
echo   Target RID:        win-x64
echo   Configuration:     Debug (with debug symbols)
echo   Output folder:     bin\Debug\net10.0\win-x64\
echo.

:: Step 1: Build
echo [1/2] Building win-x64 debug...
pushd "%PROJECT_DIR%"
dotnet build newdetector.csproj -c Debug -r win-x64 --no-incremental 2>&1 | findstr /v "^$"
set BUILD_RC=!ERRORLEVEL!
popd

if !BUILD_RC! neq 0 (
    echo.
    echo [ERROR] Build failed with exit code !BUILD_RC!
    echo         Check errors above.
    echo.
    pause
    exit /b !BUILD_RC!
)

:: Step 2: Show output location
set "OUTPUT_DIR=%PROJECT_DIR%\bin\Debug\net10.0\win-x64"
echo.
echo [2/2] Build succeeded.
echo.
echo   Output files in: !OUTPUT_DIR!
echo.
echo   Run with:
echo     dotnet --runtime win-x64 "!OUTPUT_DIR!\newdetector.dll"
echo   Or (if .NET 10 SDK installed):
echo     cd "!OUTPUT_DIR!"
echo     dotnet newdetector.dll
echo.
echo ==========================================================
echo.
pause
