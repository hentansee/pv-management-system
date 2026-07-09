@echo off
chcp 65001 >nul
title PV Management System

echo ========================================
echo   PV Management System - Launcher
echo ========================================
echo.

python launcher.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Launch failed. Check Python installation.
    echo         pip install -r requirements.txt
    pause
)
