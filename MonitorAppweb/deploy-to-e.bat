@echo off
REM deploy-to-e.bat -- Wrapper to call deploy-to-e.ps1 with proper execution policy.
REM Usage:
REM   deploy-to-e.bat                   -> copies to E:\MonitorAppweb
REM   set DEST_PATH=E:\custom\path ^& deploy-to-e.bat  -> copies to custom path
REM Double-click this file, or run from Command Prompt.

cd /d "%~dp0"

if exist "%~dp0deploy-to-e.ps1" (
    powershell -ExecutionPolicy Bypass -NoProfile -File "%~dp0deploy-to-e.ps1"
) else (
    echo deploy-to-e.ps1 not found in this directory.
    exit /b 1
)
