#!/bin/bash

echo "========================================"
echo "  Winna Blackjack Bot - Setup"
echo "========================================"
echo

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    if ! command -v python &> /dev/null; then
        echo "[ERROR] Python is not installed"
        echo
        echo "Please install Python 3.8 or higher:"
        echo "  macOS: brew install python3"
        echo "  Ubuntu/Debian: sudo apt install python3 python3-pip"
        echo "  Fedora: sudo dnf install python3 python3-pip"
        exit 1
    fi
    PYTHON_CMD="python"
else
    PYTHON_CMD="python3"
fi

echo "[OK] Python found"
$PYTHON_CMD --version
echo

# Get script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Upgrade pip
echo "[*] Upgrading pip..."
$PYTHON_CMD -m pip install --upgrade pip --quiet

# Install dependencies
echo "[*] Installing dependencies..."
$PYTHON_CMD -m pip install -r "$SCRIPT_DIR/requirements.txt"

if [ $? -ne 0 ]; then
    echo
    echo "[WARNING] Some packages may have failed. Trying individual installation..."
    $PYTHON_CMD -m pip install requests
    $PYTHON_CMD -m pip install selenium
    $PYTHON_CMD -m pip install webdriver-manager
fi

echo
echo "========================================"
echo "  Setup Complete!"
echo "========================================"
echo
echo "Run the bot with: python3 winna_blackjack_gui.py"
echo
