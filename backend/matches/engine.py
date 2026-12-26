"""Adds the next scripted ball to a match and tells every WebSocket listener.

Both the background simulator and the admin "simulate" endpoint call advance(). The match row is
locked (SELECT ... FOR UPDATE) while a ball is written, so two writers can never get the same seq.
"""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from predictions.models import Prediction
from predictions.service import score_over

from .models import Ball, Match
from .script import SCRIPT, TEAMS

DEMO_ID = "demo"
KEEP_CYCLES = 3  # older cycles are deleted to keep the database small


def group_name(match_id):
    return f"match_{match_id}"


def get_demo_match():
    match, _ = Match.objects.get_or_create(id=DEMO_ID, defaults={"team_a": TEAMS[0], "team_b": TEAMS[1]})
    return match


def advance(match_id=DEMO_ID, count=1):
    """Write the next `count` scripted balls. Returns them as messages, in seq order."""
    if match_id == DEMO_ID:
        get_demo_match()
    created = []
    with transaction.atomic():
        match = Match.objects.select_for_update().get(id=match_id)
        for _ in range(count):
            if match.script_pos >= len(SCRIPT):  # end of the script: start a new cycle
                match.current_cycle += 1
                match.script_pos = 0
                old = match.current_cycle - KEEP_CYCLES
                Ball.objects.filter(match=match, cycle__lte=old).delete()
                Prediction.objects.filter(match=match, cycle__lte=old).delete()  # points stay in Score
            d = SCRIPT[match.script_pos]
            match.last_seq += 1
            match.script_pos += 1
            created.append(
                Ball.objects.create(
                    match=match,
                    seq=match.last_seq,
                    cycle=match.current_cycle,
                    innings=d["innings"],
                    over=d["over"],
                    ball_in_over=d["ball_in_over"],
                    batting=d["batting"],
                    batter=d["batter"],
                    bowler=d["bowler"],
                    runs=d["runs"],
                    extras=d["extras"],
                    extra_type=d["extra_type"] or "",
                    is_legal=d["is_legal"],
                    is_wicket=d["is_wicket"],
                    ends_over=d["ends_over"],
                    commentary=d["commentary"],
                    score_runs=d["score"]["runs"],
                    score_wickets=d["score"]["wickets"],
                    score_legal_balls=d["score"]["legal_balls"],
                    target=d["score"]["target"],
                )
            )
            if d["ends_over"]:  # same transaction + row lock as the ball: no double scoring
                score_over(match, match.current_cycle, d["innings"], d["over"])
        match.save(update_fields=["current_cycle", "script_pos", "last_seq"])
    return [b.to_message() for b in created]


async def broadcast(match_id, messages):
    layer = get_channel_layer()
    for msg in messages:
        await layer.group_send(group_name(match_id), {"type": "ball.event", "ball": msg})


def broadcast_sync(match_id, messages):
    async_to_sync(broadcast)(match_id, messages)
