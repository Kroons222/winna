"""
Winna House Blackjack Bot Client

A complete blackjack bot with:
- API client for Winna.com blackjack
- Basic strategy implementation for Winna rules:
  * Unlimited decks
  * Dealer stands on soft 17
  * Blackjack pushes against dealer blackjack
  * Split allowed once
  * Split aces receive one card only
  * Double down on any first two cards
  * Double down allowed after split
- Automated bot runner with statistics
"""

print("=" * 50)
print("WINNA BLACKJACK BOT v1.0 - LOADED")
print("=" * 50)

import requests
import logging
from dataclasses import dataclass
from typing import Optional
from enum import Enum

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class Action(Enum):
    MAIN = "main"
    HIT = "hit"
    STAND = "stand"
    DOUBLE = "double"
    SPLIT = "split"
    INSURANCE = "insurance"
    NO_INSURANCE = "noInsurance"


@dataclass
class Card:
    suit: str
    rank: str

    def value(self) -> int:
        """Return the blackjack value of the card."""
        if self.rank in ('J', 'Q', 'K'):
            return 10
        elif self.rank == 'A':
            return 11
        else:
            return int(self.rank)

    def __str__(self) -> str:
        suit_symbols = {'S': '♠', 'H': '♥', 'D': '♦', 'C': '♣'}
        return f"{self.rank}{suit_symbols.get(self.suit, self.suit)}"


@dataclass
class Hand:
    cards: list[Card]
    soft: int
    hard: int

    def has_ace(self) -> bool:
        """Check if hand contains an ace."""
        return any(card.rank == 'A' for card in self.cards)

    def get_hard_total(self) -> int:
        """Calculate hard total (all aces = 1)."""
        total = 0
        for card in self.cards:
            if card.rank == 'A':
                total += 1
            elif card.rank in ('J', 'Q', 'K'):
                total += 10
            else:
                total += int(card.rank)
        return total

    def get_soft_total(self) -> int:
        """Calculate soft total (one ace = 11 if possible)."""
        hard = self.get_hard_total()
        if self.has_ace() and hard + 10 <= 21:
            return hard + 10
        return hard

    def is_soft(self) -> bool:
        """Check if hand is soft (has usable ace counting as 11)."""
        if not self.cards:
            return False
        return self.has_ace() and self.get_hard_total() + 10 <= 21

    def best_value(self) -> int:
        """Return the best (highest non-bust) value."""
        if not self.cards:
            return self.soft if self.soft <= 21 else self.hard
        soft = self.get_soft_total()
        return soft if soft <= 21 else self.get_hard_total()

    def is_pair(self) -> bool:
        """Check if hand is a pair."""
        return len(self.cards) == 2 and self.cards[0].rank == self.cards[1].rank

    def get_upcard_index(self) -> int:
        """Get dealer upcard index: 0-7 for 2-9, 8 for 10/J/Q/K, 9 for A"""
        if not self.cards:
            raise ValueError("No cards in hand")
        rank = self.cards[0].rank
        if rank == 'A':
            return 9
        elif rank in ('10', 'J', 'Q', 'K'):
            return 8
        else:
            return int(rank) - 2

    def __str__(self) -> str:
        cards_str = ' '.join(str(c) for c in self.cards)
        return f"[{cards_str}]={self.best_value()}{'s' if self.is_soft() else ''}"


@dataclass
class GameState:
    round_id: str
    player_hand: Hand
    dealer_upcard: Hand
    dealer_hand: Optional[Hand]
    next_actions: list[str]
    result: Optional[str]
    win_amount: float
    doubled: bool
    is_complete: bool
    final_win: Optional[float]


class BlackjackClient:
    """Client for interacting with Winna.com blackjack API."""

    def __init__(self, base_url: str = "https://originals.winna.com", headers: Optional[dict] = None):
        self.base_url = base_url.rstrip('/')
        self.headers = headers or {}
        self.headers.setdefault('Content-Type', 'application/json')
        self.headers.setdefault('Accept', 'application/json')
        self.current_round_id: Optional[int] = None
        self.balance: Optional[float] = None

    def _make_request(self, action: str, bet: Optional[float] = None) -> GameState:
        """Make an API request and return parsed game state."""

        if action == "main":
            # Start a new round
            if bet is None:
                raise ValueError("Bet amount required for starting a round")
            payload = {
                "bet": bet,
                "turbo": False,
                "data": {
                    "baseBet": bet,
                    "hands": 1
                }
            }
            url = f"{self.base_url}/blackjack/play"
        elif action == "no_insurance":
            # Decline insurance - special format with value field
            if self.current_round_id is None:
                raise ValueError("No active round. Start a round first.")
            payload = {
                "id": self.current_round_id,
                "data": {
                    "type": "insurance",
                    "value": False
                }
            }
            url = f"{self.base_url}/blackjack/turn"
        else:
            # Take an action on current round
            if self.current_round_id is None:
                raise ValueError("No active round. Start a round first.")
            payload = {
                "id": self.current_round_id,
                "data": {
                    "type": action
                }
            }
            url = f"{self.base_url}/blackjack/turn"

        response = requests.post(
            url,
            json=payload,
            headers=self.headers
        )
        response.raise_for_status()
        data = response.json()

        # Debug: log raw response structure for troubleshooting
        logger.debug(f"Raw API response: {data}")

        return self._parse_response(data)

    def _parse_response(self, data: dict) -> GameState:
        """Parse Winna API response into GameState."""
        self.current_round_id = data.get('id')

        if 'balance' in data:
            self.balance = data['balance']

        game_data = data.get('data', {})
        status = data.get('status', '')

        # Map Winna card type to suit letter
        suit_map = {'hearts': 'H', 'diamonds': 'D', 'spades': 'S', 'clubs': 'C'}

        # Parse player hand (current hand based on currentHand index)
        player_hands = game_data.get('player', [])
        current_hand_idx = game_data.get('currentHand', 0)

        player_cards = []
        if player_hands:
            # Use current hand if valid, otherwise use first hand (for completed rounds)
            hand_idx = current_hand_idx if current_hand_idx < len(player_hands) else 0
            current_player = player_hands[hand_idx]
            for c in current_player.get('cards', []):
                suit = suit_map.get(c.get('type', ''), 'S')
                rank = c.get('value', '')
                player_cards.append(Card(suit, rank))

        player_hand = Hand(
            cards=player_cards,
            soft=0,  # Will be calculated from cards
            hard=0
        )

        # Parse dealer hand
        dealer_data = game_data.get('dealer', {})
        dealer_cards = []
        for c in dealer_data.get('cards', []):
            suit = suit_map.get(c.get('type', ''), 'S')
            rank = c.get('value', '')
            dealer_cards.append(Card(suit, rank))

        dealer_hand = Hand(
            cards=dealer_cards,
            soft=0,
            hard=0
        ) if dealer_cards else None

        # Dealer upcard is the first visible card
        dealer_upcard = None
        if dealer_cards:
            first_card = dealer_cards[0]
            upcard_value = first_card.value()
            dealer_upcard = Hand(
                cards=[first_card],
                soft=upcard_value,
                hard=upcard_value if first_card.rank != 'A' else 1
            )
            logger.debug(f"Dealer upcard: {first_card} (rank={first_card.rank})")
        else:
            dealer_upcard = Hand(cards=[], soft=0, hard=0)

        # Determine available actions based on game state
        next_actions = []
        if status == 'in-progress':
            next_actions = ['hit', 'stand']

            # Check if double is available (first two cards only)
            if player_cards and len(player_cards) == 2:
                next_actions.append('double')

            # Check if split is available (pair of same rank)
            if (player_cards and len(player_cards) == 2 and
                player_cards[0].rank == player_cards[1].rank):
                # Check if this hand is already a split hand
                current_player_data = player_hands[current_hand_idx] if current_hand_idx < len(player_hands) else {}
                if not current_player_data.get('split', False):
                    next_actions.append('split')

            # Check if insurance is offered (explicit flag or dealer shows Ace on first deal)
            offer_insurance = game_data.get('offerInsurance', False)
            # Also check if dealer shows Ace and we haven't taken any actions yet
            history = game_data.get('history', [])
            if offer_insurance or (dealer_cards and dealer_cards[0].rank == 'A' and len(history) == 0 and len(player_cards) == 2):
                next_actions.insert(0, 'insurance')  # Insurance should be handled first

        # Check completion status
        is_complete = status in ['win', 'lose', 'push', 'blackjack']

        # Map result
        result = None
        if status == 'win' or status == 'blackjack':
            result = 'win'
        elif status == 'lose':
            result = 'loose'
        elif status == 'push':
            result = 'push'

        # Calculate win amount
        profit = data.get('profit', 0)
        wager = data.get('wager', 0)
        win_amount = wager + profit if profit > 0 else 0

        return GameState(
            round_id=self.current_round_id,
            player_hand=player_hand,
            dealer_upcard=dealer_upcard,
            dealer_hand=dealer_hand,
            next_actions=next_actions,
            result=result,
            win_amount=win_amount,
            doubled=False,  # Tracked via history in Winna
            is_complete=is_complete,
            final_win=win_amount if is_complete else None
        )

    def start_round(self, bet: float) -> GameState:
        """Start a new blackjack round."""
        self.current_round_id = None
        return self._make_request("main", bet=bet)

    def hit(self) -> GameState:
        """Request another card."""
        return self._make_request("hit")

    def stand(self) -> GameState:
        """Stand with current hand."""
        return self._make_request("stand")

    def double(self) -> GameState:
        """Double down (double bet, get one card, stand)."""
        return self._make_request("double")

    def split(self) -> GameState:
        """Split a pair into two hands."""
        return self._make_request("split")

    def insurance(self) -> GameState:
        """Take insurance bet (not recommended by basic strategy)."""
        return self._make_request("insurance")

    def no_insurance(self) -> GameState:
        """Decline insurance bet."""
        return self._make_request("no_insurance")


class BasicStrategy:
    """
    Basic strategy for Winna House blackjack.
    Optimized for Winna rules:
    - Unlimited decks in play
    - Dealer stands on soft 17
    - Blackjack pushes against dealer blackjack
    - Split allowed once
    - Split aces receive one card only (no hits)
    - Double down allowed on any first two cards
    - Double down allowed after a split

    All decisions calculated directly from cards - no API value dependencies.
    """

    # Dealer upcard index: 2=0, 3=1, 4=2, 5=3, 6=4, 7=5, 8=6, 9=7, 10/J/Q/K=8, A=9
    # H=Hit, S=Stand, D=Double(else hit), Ds=Double(else stand), P=Split

    # Hard totals (no usable ace)
    # For dealer stands on soft 17 with unlimited decks
    #                        2    3    4    5    6    7    8    9   10    A
    HARD = {
        4:  ['H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H'],
        5:  ['H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H'],
        6:  ['H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H'],
        7:  ['H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H'],
        8:  ['H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H'],
        9:  ['H', 'D', 'D', 'D', 'D', 'H', 'H', 'H', 'H', 'H'],
        10: ['D', 'D', 'D', 'D', 'D', 'D', 'D', 'D', 'H', 'H'],
        11: ['D', 'D', 'D', 'D', 'D', 'D', 'D', 'D', 'D', 'D'],
        12: ['H', 'H', 'S', 'S', 'S', 'H', 'H', 'H', 'H', 'H'],
        13: ['S', 'S', 'S', 'S', 'S', 'H', 'H', 'H', 'H', 'H'],
        14: ['S', 'S', 'S', 'S', 'S', 'H', 'H', 'H', 'H', 'H'],
        15: ['S', 'S', 'S', 'S', 'S', 'H', 'H', 'H', 'H', 'H'],
        16: ['S', 'S', 'S', 'S', 'S', 'H', 'H', 'H', 'H', 'H'],
        17: ['S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S'],
        18: ['S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S'],
        19: ['S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S'],
        20: ['S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S'],
        21: ['S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S'],
    }

    # Soft hands (Ace counted as 11)
    # Double allowed on any two cards
    #                        2    3    4    5    6    7    8    9   10    A
    SOFT = {
        12: ['H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H', 'H'],  # A,A (if no split)
        13: ['H', 'H', 'H', 'D', 'D', 'H', 'H', 'H', 'H', 'H'],  # A,2
        14: ['H', 'H', 'H', 'D', 'D', 'H', 'H', 'H', 'H', 'H'],  # A,3
        15: ['H', 'H', 'D', 'D', 'D', 'H', 'H', 'H', 'H', 'H'],  # A,4
        16: ['H', 'H', 'D', 'D', 'D', 'H', 'H', 'H', 'H', 'H'],  # A,5
        17: ['H', 'D', 'D', 'D', 'D', 'H', 'H', 'H', 'H', 'H'],  # A,6
        18: ['Ds','Ds','Ds','Ds','Ds','S', 'S', 'H', 'H', 'H'],  # A,7
        19: ['S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S'],  # A,8
        20: ['S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S'],  # A,9
        21: ['S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S'],  # A,10
    }

    # Pairs - P=Split, H=Hit, S=Stand, D=Double, Ds=Double/Stand
    # Split allowed once, double after split allowed
    # Split aces receive one card only (handled by game, we just choose to split)
    #                        2    3    4    5    6    7    8    9   10    A
    PAIRS = {
        2:  ['P', 'P', 'P', 'P', 'P', 'P', 'H', 'H', 'H', 'H'],  # 2,2
        3:  ['P', 'P', 'P', 'P', 'P', 'P', 'H', 'H', 'H', 'H'],  # 3,3
        4:  ['H', 'H', 'H', 'P', 'P', 'H', 'H', 'H', 'H', 'H'],  # 4,4
        5:  ['D', 'D', 'D', 'D', 'D', 'D', 'D', 'D', 'H', 'H'],  # 5,5 (never split, treat as 10)
        6:  ['P', 'P', 'P', 'P', 'P', 'H', 'H', 'H', 'H', 'H'],  # 6,6
        7:  ['P', 'P', 'P', 'P', 'P', 'P', 'H', 'H', 'H', 'H'],  # 7,7
        8:  ['P', 'P', 'P', 'P', 'P', 'P', 'P', 'P', 'P', 'P'],  # 8,8 (always split)
        9:  ['P', 'P', 'P', 'P', 'P', 'S', 'P', 'P', 'S', 'S'],  # 9,9
        10: ['S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S', 'S'],  # 10,10 (never split)
        11: ['P', 'P', 'P', 'P', 'P', 'P', 'P', 'P', 'P', 'P'],  # A,A (always split)
    }

    @classmethod
    def get_dealer_index(cls, dealer_upcard: Hand) -> int:
        """Get dealer index from first card. Returns 0-9."""
        if not dealer_upcard.cards:
            raise ValueError("Dealer has no cards!")

        rank = dealer_upcard.cards[0].rank
        if rank == 'A':
            return 9
        elif rank in ('10', 'J', 'Q', 'K'):
            return 8
        else:
            return int(rank) - 2

    @classmethod
    def get_decision(cls, player_hand: Hand, dealer_upcard: Hand, available_actions: list[str]) -> str:
        """Get optimal basic strategy decision."""

        # === STEP 1: Get dealer index from actual card ===
        dealer_idx = cls.get_dealer_index(dealer_upcard)
        dealer_card = dealer_upcard.cards[0]

        # === STEP 2: Check for pair (must be exactly 2 cards with same rank) ===
        is_pair = (len(player_hand.cards) == 2 and
                   player_hand.cards[0].rank == player_hand.cards[1].rank)

        # === STEP 3: Check if player has an ace (for soft hand) ===
        has_ace = any(c.rank == 'A' for c in player_hand.cards)

        # === STEP 4: Calculate hand totals ===
        hard_total = 0
        for card in player_hand.cards:
            if card.rank == 'A':
                hard_total += 1
            elif card.rank in ('J', 'Q', 'K'):
                hard_total += 10
            else:
                hard_total += int(card.rank)

        # Soft total: add 10 if has ace and won't bust
        is_soft = has_ace and (hard_total + 10 <= 21)
        soft_total = hard_total + 10 if is_soft else hard_total

        # Best value for display
        player_total = soft_total if soft_total <= 21 else hard_total

        # === STEP 5: Look up strategy (pairs first, then soft, then hard) ===
        if is_pair and 'split' in available_actions:
            # Get pair card value (A=11, face cards=10)
            pair_rank = player_hand.cards[0].rank
            if pair_rank == 'A':
                pair_value = 11
            elif pair_rank in ('J', 'Q', 'K'):
                pair_value = 10
            else:
                pair_value = int(pair_rank)

            if pair_value in cls.PAIRS:
                decision = cls.PAIRS[pair_value][dealer_idx]
                table_used = f"PAIRS[{pair_rank},{pair_rank}]"
            else:
                # Fallback to hard total
                decision = cls.HARD.get(hard_total, ['H'] * 10)[dealer_idx]
                table_used = "HARD"
        elif is_soft and soft_total in cls.SOFT:
            decision = cls.SOFT[soft_total][dealer_idx]
            table_used = "SOFT"
        elif hard_total in cls.HARD:
            decision = cls.HARD[hard_total][dealer_idx]
            table_used = "HARD"
        elif hard_total < 4:
            decision = 'H'
            table_used = "DEFAULT"
        else:
            decision = 'S'
            table_used = "DEFAULT"

        # === STEP 6: Log decision for verification ===
        soft_marker = 's' if is_soft else ''
        pair_marker = ' (pair)' if is_pair else ''
        logger.info(f"  >> {table_used}[{player_total}{soft_marker}]{pair_marker} vs {dealer_card}(idx={dealer_idx}) = {decision}")

        # === STEP 7: Convert to action ===
        if decision == 'P':
            return 'split' if 'split' in available_actions else 'hit'
        elif decision == 'H':
            return 'hit'
        elif decision == 'S':
            return 'stand'
        elif decision == 'D':
            return 'double' if 'double' in available_actions else 'hit'
        elif decision == 'Ds':
            return 'double' if 'double' in available_actions else 'stand'
        else:
            return 'stand'

    @staticmethod
    def should_take_insurance() -> bool:
        """Never take insurance."""
        return False


@dataclass
class RoundResult:
    """Result of a single round."""
    player_hand: str
    dealer_hand: str
    decisions: list[str]
    result: str
    bet: float
    win: float
    profit: float


@dataclass
class BotStatistics:
    """Statistics tracked by the bot."""
    rounds_played: int = 0
    wins: int = 0
    losses: int = 0
    pushes: int = 0
    total_bet: float = 0.0
    total_won: float = 0.0

    @property
    def win_rate(self) -> float:
        if self.rounds_played == 0:
            return 0.0
        return self.wins / self.rounds_played

    @property
    def profit(self) -> float:
        return self.total_won - self.total_bet

    def __str__(self) -> str:
        return (
            f"=== Bot Statistics ===\n"
            f"Rounds Played: {self.rounds_played}\n"
            f"Wins: {self.wins} | Losses: {self.losses} | Pushes: {self.pushes}\n"
            f"Win Rate: {self.win_rate:.1%}\n"
            f"Total Bet: ${self.total_bet:.2f}\n"
            f"Total Won: ${self.total_won:.2f}\n"
            f"Profit/Loss: ${self.profit:+.2f}"
        )


class BlackjackBot:
    """Automated blackjack bot using basic strategy."""

    def __init__(self, client: BlackjackClient, bet_amount: float = 10.0):
        self.client = client
        self.bet_amount = bet_amount
        self.strategy = BasicStrategy()
        self.stats = BotStatistics()
        self.round_history: list[RoundResult] = []

    def play_round(self) -> RoundResult:
        """Play a single round using basic strategy."""
        decisions = []
        bet = self.bet_amount

        # Start the round
        state = self.client.start_round(bet)
        logger.info(f"New round started - Player: {state.player_hand} | Dealer shows: {state.dealer_upcard}")

        # Handle insurance if offered
        if 'insurance' in state.next_actions:
            if self.strategy.should_take_insurance():
                state = self.client.insurance()
                decisions.append('insurance')
                logger.info("Took insurance")
            else:
                state = self.client.no_insurance()
                decisions.append('noInsurance')
                logger.info("Declined insurance")

        # Play the hand
        while not state.is_complete:
            action = self.strategy.get_decision(
                state.player_hand,
                state.dealer_upcard,
                state.next_actions
            )

            decisions.append(action)
            logger.info(f"Decision: {action} (Player: {state.player_hand})")

            if action == 'hit':
                state = self.client.hit()
            elif action == 'stand':
                state = self.client.stand()
            elif action == 'double':
                state = self.client.double()
                bet *= 2
            else:
                logger.warning(f"Unknown action: {action}, standing")
                state = self.client.stand()

        # Round complete - get results
        result = state.result or 'unknown'
        win_amount = state.final_win or 0

        dealer_str = str(state.dealer_hand) if state.dealer_hand else str(state.dealer_upcard)

        logger.info(f"Round complete - Result: {result} | Dealer: {dealer_str} | Win: ${win_amount:.2f}")

        # Update statistics
        self.stats.rounds_played += 1
        self.stats.total_bet += bet
        self.stats.total_won += win_amount

        if result == 'win':
            self.stats.wins += 1
        elif result == 'loose':
            self.stats.losses += 1
        elif result == 'push':
            self.stats.pushes += 1

        # Create round result
        round_result = RoundResult(
            player_hand=str(state.player_hand),
            dealer_hand=dealer_str,
            decisions=decisions,
            result=result,
            bet=bet,
            win=win_amount,
            profit=win_amount - bet
        )
        self.round_history.append(round_result)

        return round_result

    def run(self, num_rounds: int) -> BotStatistics:
        """Run the bot for a specified number of rounds."""
        logger.info(f"Starting bot - Playing {num_rounds} rounds at ${self.bet_amount}/hand")

        if self.client.balance is not None:
            logger.info(f"Starting balance: ${self.client.balance:.2f}")

        for i in range(num_rounds):
            try:
                logger.info(f"\n--- Round {i + 1}/{num_rounds} ---")
                self.play_round()
            except requests.RequestException as e:
                logger.error(f"API error in round {i + 1}: {e}")
                continue
            except Exception as e:
                logger.error(f"Error in round {i + 1}: {e}")
                continue

        logger.info(f"\n{self.stats}")

        if self.client.balance is not None:
            logger.info(f"Final balance: ${self.client.balance:.2f}")

        return self.stats

    def print_history(self):
        """Print detailed round history."""
        print("\n=== Round History ===")
        for i, r in enumerate(self.round_history, 1):
            print(f"Round {i}: {r.player_hand} vs {r.dealer_hand}")
            print(f"  Decisions: {' -> '.join(r.decisions)}")
            print(f"  Result: {r.result} | Bet: ${r.bet:.2f} | Won: ${r.win:.2f} | P/L: ${r.profit:+.2f}")


def main():
    """Main entry point for the Winna blackjack bot."""
    import argparse

    parser = argparse.ArgumentParser(description='Winna House Blackjack Bot')
    parser.add_argument('-n', '--num-rounds', type=int, default=10,
                        help='Number of rounds to play (default: 10)')
    parser.add_argument('-b', '--bet', type=float, default=1.0,
                        help='Bet amount per hand (default: 1.0)')
    parser.add_argument('--url', type=str, default='https://originals.winna.com',
                        help='API base URL')
    parser.add_argument('--token', type=str, default=None,
                        help='JWT token from Winna')
    parser.add_argument('--sid', type=str, default=None,
                        help='Session ID from Winna')
    parser.add_argument('-v', '--verbose', action='store_true',
                        help='Enable verbose logging')
    parser.add_argument('--history', action='store_true',
                        help='Print detailed round history at end')

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Set up headers for Winna API
    headers = {
        'Origin': 'https://games.winna.com',
        'Referer': 'https://games.winna.com/',
    }
    if args.token:
        headers['token'] = args.token
    if args.sid:
        headers['sid'] = args.sid

    # Create client and bot
    client = BlackjackClient(base_url=args.url, headers=headers)
    bot = BlackjackBot(client, bet_amount=args.bet)

    # Run the bot
    stats = bot.run(args.num_rounds)

    if args.history:
        bot.print_history()

    return stats


if __name__ == '__main__':
    main()
