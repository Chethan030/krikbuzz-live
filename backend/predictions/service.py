"""Prediction rules.

- You may only predict the NEXT over: the first over that has not had a ball bowled yet.
  It locks the moment its first ball is bowled.
- Points: right bucket 10, neighbouring bucket 3, otherwise 0.
- Scoring runs inside engine.advance(), in the same transaction and under the same Match row lock
  that writes the ball. It only touches predictions whose points are still NULL, so running it twice
  can never award points twice (idempotent).
"""
from django.db.models import F, Sum

from matches.script import OVER_START, OVERS, SCRIPT

from .models import BUCKETS, Prediction, Score

EXACT_POINTS = 10
ADJACENT_POINTS = 3


def bucket_for(runs):
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def points_for(guess, actual):
    gap = abs(BUCKETS.index(guess) - BUCKETS.index(actual))
    return EXACT_POINTS if gap == 0 else ADJACENT_POINTS if gap == 1 else 0


def open_over(match):
    """The over fans can predict right now, as (cycle, innings, over).

    match.script_pos is the index of the next ball to bowl. Every over whose first ball is before that
    index has started. The open over is the first one whose first ball is at or after it; if there is
    none left in this cycle, it is the first over of the next cycle.
    """
    pos = match.script_pos if match.script_pos < len(SCRIPT) else len(SCRIPT)
    for key in OVERS:
        if OVER_START[key] >= pos:
            return (match.current_cycle, *key)
    return (match.current_cycle + 1, *OVERS[0])


def check_target(match, innings, over):
    """Return (cycle, None) if (innings, over) can be predicted now, else (None, (status, message))."""
    cycle, o_inn, o_over = open_over(match)
    if (innings, over) == (o_inn, o_over):
        return cycle, None
    key = (innings, over)
    if key not in OVER_START:
        return None, (400, "That over is not in this match.")
    started = cycle > match.current_cycle or OVER_START[key] < OVER_START[(o_inn, o_over)]
    if started:
        return None, (409, "Predictions for that over are locked: it has already started.")
    return None, (400, f"You can only predict the next over (innings {o_inn}, over {o_over}).")


def score_over(match, cycle, innings, over):
    """Score every unscored prediction for one finished over. Call with the Match row locked."""
    from matches.models import Ball

    runs = (
        Ball.objects.filter(match=match, cycle=cycle, innings=innings, over=over)
        .aggregate(t=Sum(F("runs") + F("extras")))["t"]
        or 0
    )
    actual = bucket_for(runs)
    pending = list(
        Prediction.objects.filter(match=match, cycle=cycle, innings=innings, over=over, points__isnull=True)
    )
    for p in pending:
        p.points = points_for(p.bucket, actual)
        p.over_runs = runs
    Prediction.objects.bulk_update(pending, ["points", "over_runs"])
    for p in pending:
        score, _ = Score.objects.get_or_create(user_id=p.user_id, match=match)
        Score.objects.filter(pk=score.pk).update(
            points=F("points") + p.points,
            predictions=F("predictions") + 1,
            exact=F("exact") + (1 if p.points == EXACT_POINTS else 0),
        )
    return len(pending)


def leaderboard(match, limit=20):
    rows = (
        Score.objects.filter(match=match)
        .select_related("user")
        .order_by("-points", "-exact", "user__name", "user_id")[:limit]
    )
    return [
        {
            "rank": i + 1,
            "user_id": s.user_id,
            "name": s.user.name or "Fan",
            "points": s.points,
            "predictions": s.predictions,
            "exact": s.exact,
        }
        for i, s in enumerate(rows)
    ]
