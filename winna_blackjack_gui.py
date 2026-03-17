"""
Winna House Blackjack Bot

Features:
- Automatic browser login and auth token capture from winna.com
- Customizable wager amounts
- Live statistics and hand history
- Start/Stop controls
- Auto-installs required dependencies
- Optimized for Winna rules (dealer stands S17, split once, DAS allowed)
"""

print("=" * 50)
print("WINNA BLACKJACK BOT v1.0 - LOADING...")
print("=" * 50)

import subprocess
import sys

def install_dependencies():
    """Auto-install required packages if missing."""
    required = {
        'requests': 'requests',
        'selenium': 'selenium',
        'webdriver_manager': 'webdriver-manager'
    }

    missing = []
    for module, package in required.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(package)

    if missing:
        print(f"Installing missing packages: {', '.join(missing)}")
        try:
            subprocess.check_call(
                [sys.executable, '-m', 'pip', 'install', '--quiet'] + missing,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            print("Packages installed successfully!")
        except subprocess.CalledProcessError as e:
            print(f"Warning: Could not auto-install packages: {e}")
            print("Run: pip install requests selenium webdriver-manager")

# Auto-install on startup
install_dependencies()

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import queue
import json
import time
from dataclasses import dataclass
from typing import Optional, Callable

# Import the bot components
from winna_blackjack_bot import BlackjackClient, BasicStrategy, BotStatistics

# Try to import selenium
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service as ChromeService
    from selenium.webdriver.chrome.options import Options as ChromeOptions
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

# Try to import webdriver_manager for automatic chromedriver
try:
    from webdriver_manager.chrome import ChromeDriverManager
    WEBDRIVER_MANAGER_AVAILABLE = True
except ImportError:
    WEBDRIVER_MANAGER_AVAILABLE = False


@dataclass
class BetConfig:
    bet_amount: float
    stop_loss: float
    take_profit: float


class TokenCapture:
    """Handles browser automation to capture auth token from winna.com."""

    def __init__(self, log_callback: Callable[[str], None]):
        self.driver: Optional[webdriver.Chrome] = None
        self.log = log_callback
        self.token: Optional[str] = None
        self.sid: Optional[str] = None

    def start_browser(self) -> bool:
        """Start Chrome browser and navigate to winna.com."""
        if not SELENIUM_AVAILABLE:
            self.log("ERROR: Selenium not installed. Run: pip install selenium")
            return False

        try:
            self.log("Starting Chrome browser...")
            options = ChromeOptions()
            options.add_argument("--start-maximized")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)

            # Use persistent Chrome profile to save login data
            import os
            profile_dir = os.path.join(os.path.expanduser("~"), "WinnaBlackjackProfile")
            options.add_argument(f"--user-data-dir={profile_dir}")
            self.log(f"Using Chrome profile: {profile_dir}")

            # Enable network logging
            options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})

            if WEBDRIVER_MANAGER_AVAILABLE:
                self.log("Using webdriver-manager for ChromeDriver...")
                service = ChromeService(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=options)
            else:
                self.log("Using system ChromeDriver...")
                self.driver = webdriver.Chrome(options=options)

            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

            self.log("Navigating to winna.com...")
            self.driver.get("https://winna.com")

            self.log("Browser opened. Login data will be saved for future sessions.")
            self.log("Go to: Games -> Originals -> Blackjack")
            self.log("Click 'Capture Token' once you're in a blackjack game.")
            return True

        except Exception as e:
            self.log(f"ERROR starting browser: {e}")
            return False

    def capture_token(self) -> Optional[str]:
        """Attempt to capture the auth token and session ID from winna.com."""
        if not self.driver:
            self.log("ERROR: Browser not started")
            return None

        try:
            self.log("Searching for Winna auth token...")

            # Method 1: Check network logs for token header (most reliable for Winna)
            self.log("Checking network logs for token...")
            logs = self.driver.get_log('performance')
            for log_entry in reversed(logs):  # Check most recent first
                try:
                    message = json.loads(log_entry['message'])
                    if message.get('message', {}).get('method') == 'Network.requestWillBeSent':
                        headers = message['message']['params'].get('request', {}).get('headers', {})

                        # Look for Winna's 'token' header (JWT)
                        token_header = headers.get('token', '')
                        if token_header and token_header.startswith('eyJ') and len(token_header) > 50:
                            self.log("Found JWT token in network request 'token' header")
                            self.token = token_header

                            # Also try to get session ID
                            sid_header = headers.get('sid', '')
                            if sid_header:
                                self.sid = sid_header
                                self.log(f"Found session ID: {sid_header[:20]}...")

                            return self.token
                except:
                    continue

            # Method 2: Check localStorage
            self.log("Checking localStorage...")
            local_storage = self.driver.execute_script(
                "return Object.entries(localStorage).reduce((acc, [k, v]) => { acc[k] = v; return acc; }, {});"
            )

            for key, value in local_storage.items():
                key_lower = key.lower()
                if any(term in key_lower for term in ['token', 'auth', 'jwt', 'session', 'access', 'winna']):
                    self.log(f"Found potential token in localStorage['{key}']")
                    try:
                        parsed = json.loads(value)
                        if isinstance(parsed, dict):
                            # Look for JWT token in nested objects
                            for k, v in parsed.items():
                                if isinstance(v, str) and v.startswith('eyJ') and len(v) > 50:
                                    self.token = v
                                    self.log(f"Extracted JWT token from {key}.{k}")
                                    return self.token
                        elif isinstance(parsed, str) and parsed.startswith('eyJ') and len(parsed) > 50:
                            self.token = parsed
                            return self.token
                    except:
                        if value.startswith('eyJ') and len(value) > 50:
                            self.token = value
                            return self.token

            # Method 3: Check sessionStorage
            self.log("Checking sessionStorage...")
            session_storage = self.driver.execute_script(
                "return Object.entries(sessionStorage).reduce((acc, [k, v]) => { acc[k] = v; return acc; }, {});"
            )

            for key, value in session_storage.items():
                if value.startswith('eyJ') and len(value) > 50:
                    self.log(f"Found JWT token in sessionStorage['{key}']")
                    self.token = value
                    return self.token

            # Method 4: Check cookies
            self.log("Checking cookies...")
            cookies = self.driver.get_cookies()
            for cookie in cookies:
                value = cookie.get('value', '')
                if value.startswith('eyJ') and len(value) > 50:
                    self.log(f"Found JWT token in cookie '{cookie['name']}'")
                    self.token = value
                    return self.token

            # Method 5: Check for Winna-specific window objects
            self.log("Checking window object...")
            window_checks = [
                "window.__AUTH__?.token",
                "window.__NUXT__?.state?.auth?.token",
                "window.__INITIAL_STATE__?.user?.token",
            ]
            for check in window_checks:
                try:
                    result = self.driver.execute_script(f"return {check};")
                    if result and str(result).startswith('eyJ') and len(str(result)) > 50:
                        self.log(f"Found token in {check}")
                        self.token = str(result)
                        return self.token
                except:
                    continue

            self.log("Could not automatically find token.")
            self.log("Make sure you are logged in and have opened the blackjack game.")
            self.log("Try starting a hand manually, then click 'Capture Token' again.")
            return None

        except Exception as e:
            self.log(f"ERROR capturing token: {e}")
            return None

    def close(self):
        """Close the browser."""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None


class WinnaBlackjackGUI:
    """Main GUI application for the Winna House Blackjack bot."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Winna House Blackjack")
        self.root.geometry("800x650")
        self.root.minsize(700, 550)

        # State
        self.token_capture: Optional[TokenCapture] = None
        self.auth_token: Optional[str] = None
        self.session_id: Optional[str] = None
        self.bot_running = False
        self.bot_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        self.log_queue = queue.Queue()
        self.stats = BotStatistics()
        self.starting_balance: Optional[float] = None

        # Build UI
        self._create_widgets()
        self._start_log_consumer()

    def _create_widgets(self):
        """Create all GUI widgets."""
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # === Token Section ===
        token_frame = ttk.LabelFrame(main_frame, text="Authentication", padding="10")
        token_frame.pack(fill=tk.X, pady=(0, 10))

        token_buttons = ttk.Frame(token_frame)
        token_buttons.pack(fill=tk.X)

        self.btn_open_browser = ttk.Button(token_buttons, text="Open winna.com", command=self._open_browser)
        self.btn_open_browser.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_capture_token = ttk.Button(token_buttons, text="Capture Token", command=self._capture_token, state=tk.DISABLED)
        self.btn_capture_token.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_close_browser = ttk.Button(token_buttons, text="Close Browser", command=self._close_browser, state=tk.DISABLED)
        self.btn_close_browser.pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(token_buttons, text="Manual Token:").pack(side=tk.LEFT, padx=(10, 5))
        self.token_entry = ttk.Entry(token_buttons, width=40, show="*")
        self.token_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        self.btn_use_manual = ttk.Button(token_buttons, text="Use", command=self._use_manual_token)
        self.btn_use_manual.pack(side=tk.LEFT)

        self.token_status = ttk.Label(token_frame, text="Status: No token", foreground="red")
        self.token_status.pack(anchor=tk.W, pady=(5, 0))

        # === Betting Configuration ===
        config_frame = ttk.LabelFrame(main_frame, text="Betting Configuration", padding="10")
        config_frame.pack(fill=tk.X, pady=(0, 10))

        row1 = ttk.Frame(config_frame)
        row1.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(row1, text="Bet Amount: $").pack(side=tk.LEFT)
        self.bet_var = tk.StringVar(value="1.00")
        self.bet_entry = ttk.Entry(row1, textvariable=self.bet_var, width=10)
        self.bet_entry.pack(side=tk.LEFT, padx=(0, 20))

        ttk.Label(row1, text="Stop Loss: $").pack(side=tk.LEFT)
        self.stop_loss_var = tk.StringVar(value="50.00")
        self.stop_loss_entry = ttk.Entry(row1, textvariable=self.stop_loss_var, width=10)
        self.stop_loss_entry.pack(side=tk.LEFT, padx=(0, 20))

        ttk.Label(row1, text="Take Profit: $").pack(side=tk.LEFT)
        self.take_profit_var = tk.StringVar(value="50.00")
        self.take_profit_entry = ttk.Entry(row1, textvariable=self.take_profit_var, width=10)
        self.take_profit_entry.pack(side=tk.LEFT, padx=(0, 20))

        ttk.Label(row1, text="Max Rounds:").pack(side=tk.LEFT)
        self.max_rounds_var = tk.StringVar(value="100")
        self.max_rounds_entry = ttk.Entry(row1, textvariable=self.max_rounds_var, width=10)
        self.max_rounds_entry.pack(side=tk.LEFT)

        # Quick bet buttons
        row2 = ttk.Frame(config_frame)
        row2.pack(fill=tk.X)

        ttk.Label(row2, text="Quick Bet:").pack(side=tk.LEFT, padx=(0, 10))
        for amount in ["0.10", "0.50", "1.00", "5.00", "10.00", "25.00", "50.00", "100.00"]:
            btn = ttk.Button(row2, text=f"${amount}", width=8,
                            command=lambda a=amount: self.bet_var.set(a))
            btn.pack(side=tk.LEFT, padx=2)

        # === Control Buttons ===
        control_frame = ttk.Frame(main_frame)
        control_frame.pack(fill=tk.X, pady=(0, 10))

        self.btn_start = ttk.Button(control_frame, text="Start Bot", command=self._start_bot, state=tk.DISABLED)
        self.btn_start.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_stop = ttk.Button(control_frame, text="Stop Bot", command=self._stop_bot, state=tk.DISABLED)
        self.btn_stop.pack(side=tk.LEFT, padx=(0, 20))

        self.btn_reset_stats = ttk.Button(control_frame, text="Reset Stats", command=self._reset_stats)
        self.btn_reset_stats.pack(side=tk.LEFT)

        # === Statistics Display ===
        stats_frame = ttk.LabelFrame(main_frame, text="Statistics", padding="10")
        stats_frame.pack(fill=tk.X, pady=(0, 10))

        stats_grid = ttk.Frame(stats_frame)
        stats_grid.pack(fill=tk.X)

        self.lbl_rounds = ttk.Label(stats_grid, text="Rounds: 0")
        self.lbl_rounds.grid(row=0, column=0, padx=10, sticky=tk.W)

        self.lbl_wins = ttk.Label(stats_grid, text="Wins: 0")
        self.lbl_wins.grid(row=0, column=1, padx=10, sticky=tk.W)

        self.lbl_losses = ttk.Label(stats_grid, text="Losses: 0")
        self.lbl_losses.grid(row=0, column=2, padx=10, sticky=tk.W)

        self.lbl_pushes = ttk.Label(stats_grid, text="Pushes: 0")
        self.lbl_pushes.grid(row=0, column=3, padx=10, sticky=tk.W)

        self.lbl_win_rate = ttk.Label(stats_grid, text="Win Rate: 0.0%")
        self.lbl_win_rate.grid(row=1, column=0, padx=10, sticky=tk.W)

        self.lbl_total_bet = ttk.Label(stats_grid, text="Total Bet: $0.00")
        self.lbl_total_bet.grid(row=1, column=1, padx=10, sticky=tk.W)

        self.lbl_total_won = ttk.Label(stats_grid, text="Total Won: $0.00")
        self.lbl_total_won.grid(row=1, column=2, padx=10, sticky=tk.W)

        self.lbl_profit = ttk.Label(stats_grid, text="Profit: $0.00", font=("TkDefaultFont", 10, "bold"))
        self.lbl_profit.grid(row=1, column=3, padx=10, sticky=tk.W)

        self.lbl_balance = ttk.Label(stats_grid, text="Balance: --")
        self.lbl_balance.grid(row=2, column=0, padx=10, sticky=tk.W)

        self.lbl_current_bet = ttk.Label(stats_grid, text="Current Bet: $0.00")
        self.lbl_current_bet.grid(row=2, column=1, padx=10, sticky=tk.W)

        # === Log Display ===
        log_frame = ttk.LabelFrame(main_frame, text="Activity Log", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, wrap=tk.WORD, font=("Consolas", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self.log_text.config(state=tk.DISABLED)

    def _log(self, message: str):
        """Add a message to the log queue."""
        timestamp = time.strftime("%H:%M:%S")
        self.log_queue.put(f"[{timestamp}] {message}")

    def _start_log_consumer(self):
        """Start consuming log messages and updating UI."""
        def consume():
            try:
                while True:
                    message = self.log_queue.get_nowait()
                    self.log_text.config(state=tk.NORMAL)
                    self.log_text.insert(tk.END, message + "\n")
                    self.log_text.see(tk.END)
                    self.log_text.config(state=tk.DISABLED)
            except queue.Empty:
                pass
            finally:
                self.root.after(100, consume)

        self.root.after(100, consume)

    def _open_browser(self):
        """Open browser to toshi.bet."""
        if not SELENIUM_AVAILABLE:
            messagebox.showerror("Missing Dependency",
                "Selenium is not installed.\n\nRun: pip install selenium webdriver-manager")
            return

        self.btn_open_browser.config(state=tk.DISABLED)
        self._log("Opening browser...")

        def open_thread():
            self.token_capture = TokenCapture(self._log)
            success = self.token_capture.start_browser()
            self.root.after(0, lambda: self._on_browser_opened(success))

        threading.Thread(target=open_thread, daemon=True).start()

    def _on_browser_opened(self, success: bool):
        """Handle browser open result."""
        if success:
            self.btn_capture_token.config(state=tk.NORMAL)
            self.btn_close_browser.config(state=tk.NORMAL)
        else:
            self.btn_open_browser.config(state=tk.NORMAL)

    def _capture_token(self):
        """Capture auth token from browser."""
        if not self.token_capture:
            return

        self._log("Attempting to capture token...")

        def capture_thread():
            token = self.token_capture.capture_token()
            self.root.after(0, lambda: self._on_token_captured(token))

        threading.Thread(target=capture_thread, daemon=True).start()

    def _on_token_captured(self, token: Optional[str]):
        """Handle token capture result."""
        if token:
            self.auth_token = token
            # Also capture session ID if available
            if self.token_capture and self.token_capture.sid:
                self.session_id = self.token_capture.sid
                self._log(f"Session ID captured: {self.session_id[:20]}...")
            self.token_status.config(text=f"Status: Token captured ({len(token)} chars)", foreground="green")
            self.btn_start.config(state=tk.NORMAL)
            self._log(f"Token captured successfully! ({len(token)} characters)")
        else:
            self._log("Token capture failed. Make sure you're in the blackjack game.")

    def _close_browser(self):
        """Close the browser."""
        if self.token_capture:
            self.token_capture.close()
            self.token_capture = None

        self.btn_open_browser.config(state=tk.NORMAL)
        self.btn_capture_token.config(state=tk.DISABLED)
        self.btn_close_browser.config(state=tk.DISABLED)
        self._log("Browser closed")

    def _use_manual_token(self):
        """Use manually entered token."""
        token = self.token_entry.get().strip()
        if not token:
            messagebox.showwarning("No Token", "Please enter a token")
            return

        self.auth_token = token
        self.token_status.config(text=f"Status: Manual token set ({len(token)} chars)", foreground="green")
        self.btn_start.config(state=tk.NORMAL)
        self._log(f"Using manual token ({len(token)} characters)")

    def _get_bet_config(self) -> Optional[BetConfig]:
        """Get bet configuration from UI."""
        try:
            bet_amount = float(self.bet_var.get())
            stop_loss = float(self.stop_loss_var.get())
            take_profit = float(self.take_profit_var.get())

            return BetConfig(
                bet_amount=bet_amount,
                stop_loss=stop_loss,
                take_profit=take_profit
            )
        except ValueError as e:
            messagebox.showerror("Invalid Input", f"Please enter valid numbers: {e}")
            return None

    def _start_bot(self):
        """Start the bot."""
        if not self.auth_token:
            messagebox.showwarning("No Token", "Please capture or enter an auth token first")
            return

        config = self._get_bet_config()
        if not config:
            return

        try:
            max_rounds = int(self.max_rounds_var.get())
        except ValueError:
            messagebox.showerror("Invalid Input", "Max rounds must be a number")
            return

        self.bot_running = True
        self.stop_event.clear()
        self.btn_start.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL)
        self._disable_config_inputs()

        self._log(f"Starting bot - Bet: ${config.bet_amount:.2f}")

        self.bot_thread = threading.Thread(
            target=self._run_bot,
            args=(config, max_rounds),
            daemon=True
        )
        self.bot_thread.start()

    def _run_bot(self, config: BetConfig, max_rounds: int):
        """Bot main loop (runs in separate thread)."""
        headers = {
            "token": self.auth_token,
            "Origin": "https://games.winna.com",
            "Referer": "https://games.winna.com/",
        }
        if self.session_id:
            headers["sid"] = self.session_id

        client = BlackjackClient(
            base_url="https://originals.winna.com",
            headers=headers
        )

        strategy = BasicStrategy()
        bet_amount = config.bet_amount

        rounds_played = 0
        self.starting_balance = None

        self.root.after(0, lambda: self.lbl_current_bet.config(text=f"Current Bet: ${bet_amount:.2f}"))

        while rounds_played < max_rounds and not self.stop_event.is_set():
            try:
                # Check stop loss / take profit
                if self.stats.rounds_played > 0:
                    if self.stats.profit <= -config.stop_loss:
                        self._log(f"Stop loss reached: ${self.stats.profit:.2f}")
                        break
                    if self.stats.profit >= config.take_profit:
                        self._log(f"Take profit reached: ${self.stats.profit:.2f}")
                        break

                current_bet = bet_amount

                # Start round
                state = client.start_round(current_bet)

                if self.starting_balance is None and client.balance is not None:
                    self.starting_balance = client.balance
                    self._log(f"Starting balance: ${self.starting_balance:.2f}")

                self._log(f"Round {rounds_played + 1}: Player {state.player_hand} vs Dealer {state.dealer_upcard}")

                if client.balance is not None:
                    self.root.after(0, lambda b=client.balance: self.lbl_balance.config(text=f"Balance: ${b:.2f}"))

                # Handle insurance if offered (dealer shows Ace)
                if 'insurance' in state.next_actions:
                    state = client.no_insurance()
                    self._log("  Declined insurance")

                # Play hand
                while not state.is_complete:
                    # Check for insurance again (in case it wasn't detected initially)
                    if 'insurance' in state.next_actions:
                        state = client.no_insurance()
                        self._log("  Declined insurance")
                        continue

                    prev_cards = len(state.player_hand.cards)
                    action = strategy.get_decision(
                        state.player_hand,
                        state.dealer_upcard,
                        state.next_actions
                    )

                    if action == 'hit':
                        state = client.hit()
                        # Show new card received
                        if len(state.player_hand.cards) > prev_cards:
                            new_card = state.player_hand.cards[-1]
                            self._log(f"  HIT -> got {new_card} -> {state.player_hand}")
                        else:
                            self._log(f"  HIT -> {state.player_hand}")
                    elif action == 'stand':
                        self._log(f"  STAND on {state.player_hand}")
                        state = client.stand()
                    elif action == 'double':
                        state = client.double()
                        current_bet *= 2
                        if len(state.player_hand.cards) > prev_cards:
                            new_card = state.player_hand.cards[-1]
                            self._log(f"  DOUBLE -> got {new_card} -> {state.player_hand}")
                        else:
                            self._log(f"  DOUBLE -> {state.player_hand}")
                    elif action == 'split':
                        self._log(f"  SPLIT {state.player_hand}")
                        state = client.split()
                        current_bet *= 2  # Split doubles the bet
                        self._log(f"  Split hand: {state.player_hand}")
                    else:
                        self._log(f"  STAND on {state.player_hand}")
                        state = client.stand()

                # Round complete
                result = state.result or 'unknown'
                win_amount = state.final_win or 0
                dealer_str = str(state.dealer_hand) if state.dealer_hand else str(state.dealer_upcard)

                self._log(f"  Result: {result.upper()} | Dealer: {dealer_str} | Won: ${win_amount:.2f}")

                # Update stats
                self.stats.rounds_played += 1
                self.stats.total_bet += current_bet
                self.stats.total_won += win_amount

                if result == 'win':
                    self.stats.wins += 1
                elif result == 'loose':
                    self.stats.losses += 1
                elif result == 'push':
                    self.stats.pushes += 1

                self.root.after(0, self._update_stats_display)

                rounds_played += 1
                time.sleep(0.5)

            except Exception as e:
                self._log(f"ERROR: {e}")
                time.sleep(2)

        self._log(f"Bot stopped after {rounds_played} rounds")
        self._log(f"Final profit: ${self.stats.profit:+.2f}")

        self.root.after(0, self._on_bot_stopped)

    def _on_bot_stopped(self):
        """Handle bot stop in main thread."""
        self.bot_running = False
        self.btn_start.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.DISABLED)
        self._enable_config_inputs()

    def _stop_bot(self):
        """Stop the bot."""
        self._log("Stopping bot...")
        self.stop_event.set()

    def _update_stats_display(self):
        """Update statistics display."""
        self.lbl_rounds.config(text=f"Rounds: {self.stats.rounds_played}")
        self.lbl_wins.config(text=f"Wins: {self.stats.wins}")
        self.lbl_losses.config(text=f"Losses: {self.stats.losses}")
        self.lbl_pushes.config(text=f"Pushes: {self.stats.pushes}")
        self.lbl_win_rate.config(text=f"Win Rate: {self.stats.win_rate:.1%}")
        self.lbl_total_bet.config(text=f"Total Bet: ${self.stats.total_bet:.2f}")
        self.lbl_total_won.config(text=f"Total Won: ${self.stats.total_won:.2f}")

        profit = self.stats.profit
        color = "green" if profit >= 0 else "red"
        self.lbl_profit.config(text=f"Profit: ${profit:+.2f}", foreground=color)

    def _reset_stats(self):
        """Reset all statistics."""
        self.stats = BotStatistics()
        self.starting_balance = None
        self._update_stats_display()
        self.lbl_balance.config(text="Balance: --")
        self.lbl_current_bet.config(text="Current Bet: $0.00")
        self._log("Statistics reset")

    def _disable_config_inputs(self):
        """Disable config inputs while bot is running."""
        self.bet_entry.config(state=tk.DISABLED)
        self.stop_loss_entry.config(state=tk.DISABLED)
        self.take_profit_entry.config(state=tk.DISABLED)
        self.max_rounds_entry.config(state=tk.DISABLED)

    def _enable_config_inputs(self):
        """Enable config inputs."""
        self.bet_entry.config(state=tk.NORMAL)
        self.stop_loss_entry.config(state=tk.NORMAL)
        self.take_profit_entry.config(state=tk.NORMAL)
        self.max_rounds_entry.config(state=tk.NORMAL)

    def run(self):
        """Start the GUI application."""
        self._log("Winna House Blackjack Bot started")
        self._log("Click 'Open winna.com' to start browser automation")
        self._log("Navigate to: Games -> Originals -> Blackjack")
        self._log("Or paste a token manually and click 'Use'")
        self.root.mainloop()


def main():
    """Main entry point."""
    app = WinnaBlackjackGUI()
    app.run()


if __name__ == '__main__':
    main()
