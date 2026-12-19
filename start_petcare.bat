@echo off
chcp 65001 >nul
title PetCare CRM - Khoi chay va Dong bo tu dong
echo ==========================================================
echo    PETCARE CRM - KHOI DONG ^& DONG BO HE THONG (1-CLICK)
echo ==========================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0sync_team.ps1"
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [LOI] Vui long kiem tra lai Docker Desktop da bat chua roi chay lai file nay.
    pause
    exit /b %ERRORLEVEL%
)
echo.
echo [OK] Dang mo trinh duyet vao PetCare CRM...
start "" "http://localhost:8080/desk/petcare-crm"
pause
