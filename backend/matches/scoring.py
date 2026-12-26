"""Pure cricket scoring rules. No Django, no database: easy to test ball by ball.

Rules used here:
- A wide or a no-ball is NOT a legal ball: it adds 1 extra run and does not count towards the over.
- Runs off the bat on a no-ball still count (and the no-ball is still not legal).
- An over is 6 legal balls. Overs are shown as "X.Y" (X full overs, Y legal balls into the next).
- Run rate = runs per over = runs / (legal balls / 6).
"""
from dataclasses import dataclass

BALLS_PER_OVER = 6
WIDE = "wide"
NO_BALL = "noball"


@dataclass(frozen=True)
class Innings:
    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0


def is_legal(extra_type):
    return extra_type not in (WIDE, NO_BALL)


def extras_for(extra_type):
    return 1 if extra_type in (WIDE, NO_BALL) else 0


def apply_ball(state: Innings, bat_runs: int, extra_type=None, is_wicket=False) -> Innings:
    """Return the innings score after one delivery."""
    if extra_type == WIDE and bat_runs:
        raise ValueError("a wide cannot have runs off the bat")
    if is_wicket and not is_legal(extra_type):
        raise ValueError("this demo only takes wickets on legal balls")
    return Innings(
        runs=state.runs + bat_runs + extras_for(extra_type),
        wickets=state.wickets + (1 if is_wicket else 0),
        legal_balls=state.legal_balls + (1 if is_legal(extra_type) else 0),
    )


def overs_text(legal_balls: int) -> str:
    return f"{legal_balls // BALLS_PER_OVER}.{legal_balls % BALLS_PER_OVER}"


def run_rate(runs: int, legal_balls: int) -> float:
    if legal_balls == 0:
        return 0.0
    return round(runs * BALLS_PER_OVER / legal_balls, 2)
