@echo off
rem Prepares MySQL 8.4 in your user folder. Run this once.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0backend\scripts\setup_mysql.ps1"
pause
