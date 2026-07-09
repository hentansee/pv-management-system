@echo off
chcp 65001 >nul
title PV Management System - Test

echo ========================================
echo   PV Management System - Test Suite
echo ========================================
echo.

python -m pytest tests/ --tb=short

if %ERRORLEVEL% EQU 0 (
    echo.
    echo [PASS] All tests passed!
) else (
    echo.
    echo [FAIL] Some tests failed. Check output above.
)

pause
