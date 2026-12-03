@echo off
title TurnoSimple - Servidor Local
echo ============================================================
echo   Iniciando TurnoSimple (Python + SQLite)...
echo ============================================================
where python >nul 2>nul
if %errorlevel%==0 (
    python server.py
) else (
    py server.py
)
pause
