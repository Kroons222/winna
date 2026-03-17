@echo off
title Winna House Blackjack Bot Setup

echo ========================================
echo   Winna House Blackjack Bot - Auto Setup
echo ========================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH
    echo.
    echo Please install Python from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation
    pause
    exit /b 1
)

echo [OK] Python found
python --version

:: Check/install pip packages
echo.
echo [*] Installing required packages...
pip install --quiet --upgrade pip
pip install --quiet -r "%~dp0requirements.txt"

if %errorlevel% neq 0 (
    echo [ERROR] Failed to install packages
    pause
    exit /b 1
)

echo [OK] All packages installed
echo.

:: Run the bot
echo [*] Starting Winna Blackjack Bot...
echo.
python "%~dp0winna_blackjack_gui.py"

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Bot exited with an error
    pause
)
