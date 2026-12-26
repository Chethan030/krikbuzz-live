"""The scripted demo match. Built once from a fixed seed, so every loop ("cycle") has the same balls.

Each entry is one delivery with the score after it already worked out by matches.scoring.
Two innings of OVERS_PER_INNINGS overs; an innings also ends at 10 wickets or when the target is passed.
"""
import random

from .scoring import NO_BALL, WIDE, Innings, apply_ball, is_legal, overs_text, run_rate

SEED = 2026
OVERS_PER_INNINGS = 10
TEAMS = ("Krik Kings", "Buzz Blasters")
PLAYERS = {
    "Krik Kings": ["A. Rao", "V. Menon", "S. Iyer", "K. Das", "R. Bhat", "N. Pillai",
                   "M. Joshi", "T. Kaur", "P. Nair", "D. Sen", "H. Gill"],
    "Buzz Blasters": ["J. Reddy", "L. Shetty", "Z. Khan", "C. Paul", "B. Varma", "G. Roy",
                      "E. Thomas", "F. Ali", "I. Shah", "O. Patel", "U. Mehta"],
}
# Weighted runs off the bat for a normal ball.
RUN_CHOICES = [0, 1, 2, 3, 4, 6]
RUN_WEIGHTS = [36, 30, 10, 2, 14, 8]


def template_commentary(d):
    who = f"{d['bowler']} to {d['batter']}"
    if d["is_wicket"]:
        return f"{who}, OUT! {d['batter']} has to go."
    if d["extra_type"] == WIDE:
        return f"{who}, wide. One extra."
    if d["extra_type"] == NO_BALL:
        extra = f" and {d['runs']} off the bat" if d["runs"] else ""
        return f"{who}, no-ball{extra}."
    words = {0: "no run", 1: "single", 2: "two runs", 3: "three runs", 4: "FOUR!", 6: "SIX!"}
    return f"{who}, {words[d['runs']]}"


def _play_innings(rng, number, batting, bowling, target=None):
    bat = PLAYERS[batting]
    bowlers = PLAYERS[bowling][-5:]
    striker, non_striker, next_in = 0, 1, 2
    state = Innings()
    out = []
    ball_in_over = 0  # legal balls bowled in the current over
    while state.legal_balls < OVERS_PER_INNINGS * 6 and state.wickets < 10:
        if target is not None and state.runs >= target:
            break
        over = state.legal_balls // 6
        roll = rng.random()
        extra_type, bat_runs, wicket = None, 0, False
        if roll < 0.05:
            extra_type = WIDE
        elif roll < 0.09:
            extra_type = NO_BALL
            bat_runs = rng.choices(RUN_CHOICES, RUN_WEIGHTS)[0]
        elif roll < 0.15:
            wicket = True
        else:
            bat_runs = rng.choices(RUN_CHOICES, RUN_WEIGHTS)[0]

        d = {
            "innings": number,
            "batting": batting,
            "over": over,
            "ball_in_over": ball_in_over + (1 if is_legal(extra_type) else 0),
            "batter": bat[striker],
            "bowler": bowlers[over % len(bowlers)],
            "runs": bat_runs,
            "extra_type": extra_type,
            "extras": 1 if extra_type else 0,
            "is_legal": is_legal(extra_type),
            "is_wicket": wicket,
        }
        state = apply_ball(state, bat_runs, extra_type, wicket)
        d["score"] = {
            "runs": state.runs,
            "wickets": state.wickets,
            "legal_balls": state.legal_balls,
            "overs": overs_text(state.legal_balls),
            "run_rate": run_rate(state.runs, state.legal_balls),
            "target": target,
        }
        d["commentary"] = template_commentary(d)
        out.append(d)

        if d["is_legal"]:
            ball_in_over += 1
        if wicket:
            striker, next_in = next_in, next_in + 1
        elif bat_runs % 2 == 1:
            striker, non_striker = non_striker, striker
        if ball_in_over == 6:  # end of over: batters swap ends
            ball_in_over = 0
            striker, non_striker = non_striker, striker
    return out, state


def build_script(seed=SEED):
    rng = random.Random(seed)
    first, s1 = _play_innings(rng, 1, TEAMS[0], TEAMS[1])
    second, _ = _play_innings(rng, 2, TEAMS[1], TEAMS[0], target=s1.runs + 1)
    balls = first + second
    for i, d in enumerate(balls):  # the last ball of each over (an innings can also end mid-over)
        nxt = balls[i + 1] if i + 1 < len(balls) else None
        d["ends_over"] = nxt is None or (nxt["innings"], nxt["over"]) != (d["innings"], d["over"])
    return balls


def over_list(script):
    """Every over in script order as (innings, over), plus the script index where each one starts."""
    overs, starts = [], {}
    for i, d in enumerate(script):
        key = (d["innings"], d["over"])
        if key not in starts:
            starts[key] = i
            overs.append(key)
    return overs, starts


SCRIPT = build_script()
OVERS, OVER_START = over_list(SCRIPT)
