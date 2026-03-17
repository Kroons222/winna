# Winna House Blackjack Bot

An automated blackjack bot for Winna.com using optimal basic strategy.

## Features

- Automated browser login with persistent Chrome profile (login saved between sessions)
- Optimal basic strategy for Winna's rules
- Real-time statistics and profit tracking
- Stop loss and take profit controls
- Customizable bet amounts

## Winna Rules Implemented

- Unlimited decks in play
- Dealer stands on soft 17
- Blackjack pushes against dealer blackjack
- Split allowed once
- Split aces receive one card only
- Double down allowed on any first two cards
- Double down allowed after split
- Insurance declined automatically (not profitable)

## Requirements

- Python 3.8 or higher
- Google Chrome browser
- Windows, macOS, or Linux

## Installation

### Quick Setup (Windows)

1. Download or clone this repository
2. Double-click `setup.bat` to install dependencies
3. Double-click `run_winna_blackjack.bat` to start the bot

### Quick Setup (macOS/Linux)

1. Download or clone this repository
2. Run the setup script:
   ```bash
   chmod +x setup.sh
   ./setup.sh
   ```
3. Run the bot:
   ```bash
   python winna_blackjack_gui.py
   ```

### Manual Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/winnablackjack.git
cd winnablackjack

# Create virtual environment (recommended)
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the bot
python winna_blackjack_gui.py
```

## Usage

1. **Start the bot** - Run `run_winna_blackjack.bat` (Windows) or `python winna_blackjack_gui.py`

2. **Open browser** - Click "Open winna.com" to launch Chrome with a persistent profile

3. **Login** - Log into your Winna account (only needed first time, login is saved)

4. **Navigate to blackjack** - Go to Games → Originals → Blackjack

5. **Capture token** - Click "Capture Token" once you're in the blackjack game

6. **Configure settings**:
   - Set your bet amount
   - Set stop loss limit
   - Set take profit target
   - Set max rounds

7. **Start playing** - Click "Start Bot" to begin automated play

## Configuration

| Setting | Description | Default |
|---------|-------------|---------|
| Bet Amount | Wager per hand | $1.00 |
| Stop Loss | Stop if losses exceed this | $50.00 |
| Take Profit | Stop if profit exceeds this | $50.00 |
| Max Rounds | Maximum hands to play | 100 |

## Files

- `winna_blackjack_bot.py` - Core bot logic and API client
- `winna_blackjack_gui.py` - GUI application
- `run_winna_blackjack.bat` - Windows launcher
- `setup.bat` - Windows dependency installer
- `setup.sh` - macOS/Linux dependency installer
- `requirements.txt` - Python dependencies

## Troubleshooting

### "Chrome not found" error
Make sure Google Chrome is installed on your system.

### "Token capture failed"
- Ensure you're logged into Winna
- Navigate to the blackjack game and start a hand manually
- Click "Capture Token" again

### Bot stops with errors
- Check your internet connection
- Ensure your Winna session hasn't expired
- Try closing the browser and starting fresh

## Disclaimer

This bot is for educational purposes only. Use at your own risk. Gambling involves financial risk. Only play with money you can afford to lose.

## License

MIT License - see LICENSE file for details.
"# winna-bj" 
