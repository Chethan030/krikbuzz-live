"""AI commentary (M6): one line per ball, built from that ball's data only, never blocking the feed.

Flow for every new ball:
1. The engine saves the ball (with the template line in `commentary`) and /ws broadcasts it at once.
2. schedule() hands the balls to a one-thread pool and returns immediately: the feed never waits.
3. The worker looks up the cache by a hash of the ball's facts. On a miss it asks the LLM.
4. The LLM line is checked: one short line, and every number in it must appear in the ball's facts.
   Anything else (or an LLM error / no key) falls back to the template line.
5. The line is saved to Ball.commentary (so REST and /ws replays get it) and pushed as
   {"type": "commentary", "seq", "text", "source"} on /ws/commentary. /ws itself stays ball-only.
"""
import hashlib
import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.db import close_old_connections

from core import llm
from matches.models import Ball
from matches.script import template_commentary

from .models import CommentaryCache

log = logging.getLogger(__name__)

MAX_LEN = 160
COOLDOWN = 60.0  # after an LLM failure, use templates for this many seconds
MAX_BACKLOG = 5  # if this many balls are waiting, skip the LLM so commentary never falls far behind
NUMBER = re.compile(r"\d+(?:\.\d+)?")

SYSTEM = (
    "You are a cricket commentator. Write ONE short, lively line (max 20 words) about the delivery "
    "described in the JSON. Use only the facts given. Do not invent numbers, players, shots or fielders. "
    "Mention a number only if it appears in the JSON. Reply with the line only."
)

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="commentary")  # one worker keeps ball order
_state = {"down_until": 0.0, "pending": 0}
_lock = threading.Lock()


def group_name(match_id):
    return f"commentary_{match_id}"


def facts(ball):
    """The only data the LLM sees: this ball and the score after it."""
    s = ball["score"]
    return {
        "innings": ball["innings"],
        "batting_team": ball["batting"],
        "bowler": ball["bowler"],
        "batter": ball["batter"],
        "runs_off_bat": ball["runs"],
        "extra": ball["extra_type"] or None,
        "wicket": ball["is_wicket"],
        "score_after": f"{s['runs']}/{s['wickets']}",
        "overs_after": s["overs"],
        "target": s["target"],
    }


def cache_key(ball):
    return hashlib.sha256(json.dumps(facts(ball), sort_keys=True).encode()).hexdigest()


def allowed_numbers(f):
    nums = set()
    for v in f.values():
        if v is None or isinstance(v, bool):
            continue
        for n in NUMBER.findall(str(v)):
            nums.add(n)
            nums.update(n.split("."))
    return nums


def clean_line(reply, f):
    """Return the LLM line if it is safe to show, else None (caller uses the template)."""
    line = (reply or "").strip().splitlines()[0].strip().strip('"').strip() if (reply or "").strip() else ""
    if not line or len(line) > MAX_LEN or "<" in line or ">" in line:
        return None
    if not set(NUMBER.findall(line)) <= allowed_numbers(f):  # a number not in the ball data = made up
        return None
    return line


def line_for(ball):
    """(text, source) for one ball message. source is cache | llm | template."""
    key = cache_key(ball)
    hit = CommentaryCache.objects.filter(key=key).first()
    if hit:
        return hit.text, "cache"
    template = template_commentary(ball)
    if not llm.enabled() or time.monotonic() < _state["down_until"] or _state["pending"] > MAX_BACKLOG:
        return template, "template"
    f = facts(ball)
    try:
        reply = llm.complete(SYSTEM, json.dumps(f), max_tokens=60, timeout=3.0)
    except llm.LLMError:
        log.warning("commentary: LLM failed, using templates for %ss", COOLDOWN)
        _state["down_until"] = time.monotonic() + COOLDOWN
        return template, "template"
    line = clean_line(reply, f)
    if line is None:
        return template, "template"
    CommentaryCache.objects.update_or_create(key=key, defaults={"text": line})
    return line, "llm"


def process(match_id, balls):
    """Worker: make, store and push the commentary for each ball. Errors never escape."""
    close_old_connections()
    try:
        layer = get_channel_layer()
        for ball in balls:
            try:
                text, source = line_for(ball)
                if text != ball["commentary"]:
                    Ball.objects.filter(match_id=match_id, seq=ball["seq"]).update(commentary=text)
                async_to_sync(layer.group_send)(
                    group_name(match_id),
                    {
                        "type": "commentary.message",
                        "message": {"seq": ball["seq"], "match_id": match_id, "text": text, "source": source},
                    },
                )
            except Exception:
                log.exception("commentary failed for ball %s", ball.get("seq"))
    finally:
        with _lock:
            _state["pending"] -= len(balls)
        close_old_connections()


def schedule(match_id, balls):
    """Queue commentary for new balls and return at once (safe to call from async code)."""
    if not getattr(settings, "COMMENTARY_ENABLED", True) or not balls:
        return None
    with _lock:
        _state["pending"] += len(balls)
    return _executor.submit(process, match_id, list(balls))
