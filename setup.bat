@echo off
title Winna Blackjack Bot - Setup
color 0A

echo ========================================
echo   Winna Blackjack Bot - Setup
echo ========================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH
    echo.
    echo Please install Python from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation
    echo.
    pause
    exit /b 1
)

echo [OK] Python found
python --version
echo.

:: Upgrade pip
echo [*] Upgrading pip...
python -m pip install --upgrade pip --quiet

:: Install dependencies
echo [*] Installing dependencies...
pip install -r "%~dp0requirements.txt"

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Failed to install some packages
    echo Trying individual package installation...
    echo.
    pip install requests
    pip install selenium
    pip install webdriver-manager
)

echo.
echo ========================================
echo   Setup Complete!
echo ========================================
echo.
echo Run 'run_winna_blackjack.bat' to start the bot.
echo.
pause
