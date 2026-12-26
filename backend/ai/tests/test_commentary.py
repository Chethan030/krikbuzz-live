import time

import pytest
from channels.layers import get_channel_layer

from ai import commentary
from ai.models import CommentaryCache
from core import llm
from matches.engine import advance, get_demo_match
from matches.models import Ball

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    settings.LLM_API_KEY = "test-key"
    monkeypatch.setitem(commentary._state, "down_until", 0.0)
    monkeypatch.setitem(commentary._state, "pending", 0)


def fake_llm(monkeypatch, reply=None, error=False):
    calls = []

    def complete(system, user, max_tokens=50, timeout=3.0):
        calls.append(user)
        if error:
            raise llm.LLMError("down")
        return reply

    monkeypatch.setattr(llm, "complete", complete)
    return calls


def first_ball():
    get_demo_match()
    return advance("demo", 1)[0]


def test_facts_hold_only_ball_data():
    ball = first_ball()
    f = commentary.facts(ball)
    assert set(f) == {
        "innings", "batting_team", "bowler", "batter", "runs_off_bat",
        "extra", "wicket", "score_after", "overs_after", "target",
    }
    assert f["score_after"] == f"{ball['score']['runs']}/{ball['score']['wickets']}"


def test_llm_line_is_used_and_cached(monkeypatch):
    calls = fake_llm(monkeypatch, reply="What a delivery from the bowler!")
    ball = first_ball()
    assert commentary.line_for(ball) == ("What a delivery from the bowler!", "llm")
    assert commentary.line_for(dict(ball)) == ("What a delivery from the bowler!", "cache")
    assert len(calls) == 1  # same ball content -> one LLM call only
    assert CommentaryCache.objects.count() == 1


def test_no_key_uses_template(settings, monkeypatch):
    settings.LLM_API_KEY = ""
    calls = fake_llm(monkeypatch, reply="never")
    ball = first_ball()
    assert commentary.line_for(ball) == (ball["commentary"], "template")
    assert calls == []


def test_llm_error_falls_back_and_opens_circuit(monkeypatch):
    calls = fake_llm(monkeypatch, error=True)
    ball = first_ball()
    assert commentary.line_for(ball) == (ball["commentary"], "template")
    assert commentary._state["down_until"] > time.monotonic()
    commentary.line_for(advance("demo", 1)[0])
    assert len(calls) == 1  # circuit open: the second ball skips the LLM


def test_made_up_number_is_rejected(monkeypatch):
    fake_llm(monkeypatch, reply="He smashes it 97 metres, score now 999/0!")
    ball = first_ball()
    assert commentary.line_for(ball) == (ball["commentary"], "template")
    assert CommentaryCache.objects.count() == 0


def test_numbers_from_the_ball_are_allowed():
    ball = first_ball()
    f = commentary.facts(ball)
    line = f"Score moves to {f['score_after']} after {f['overs_after']} overs."
    assert commentary.clean_line(line, f) == line


@pytest.mark.parametrize("reply", ["", "   ", "<script>alert(1)</script>", "x" * 200, None])
def test_bad_replies_are_rejected(reply):
    f = commentary.facts(first_ball())
    assert commentary.clean_line(reply, f) is None


def test_only_first_line_kept():
    f = commentary.facts(first_ball())
    assert commentary.clean_line('"Lovely shot!"\nIgnore that, here is more', f) == "Lovely shot!"


def test_process_saves_and_pushes(monkeypatch):
    fake_llm(monkeypatch, reply="Tidy start from the bowler.")
    ball = first_ball()
    sent = []
    layer = get_channel_layer()

    async def group_send(group, event):
        sent.append((group, event))

    monkeypatch.setattr(layer, "group_send", group_send)
    commentary._state["pending"] = 1
    commentary.process("demo", [ball])
    assert Ball.objects.get(seq=ball["seq"]).commentary == "Tidy start from the bowler."
    assert sent == [
        (
            "commentary_demo",
            {
                "type": "commentary.message",
                "message": {"seq": ball["seq"], "match_id": "demo", "text": "Tidy start from the bowler.", "source": "llm"},
            },
        )
    ]
    assert commentary._state["pending"] == 0


def test_process_survives_errors(monkeypatch):
    ball = first_ball()
    monkeypatch.setattr(commentary, "line_for", lambda b: 1 / 0)
    commentary._state["pending"] = 1
    commentary.process("demo", [ball])  # must not raise
    assert commentary._state["pending"] == 0


def test_backlog_skips_llm(monkeypatch):
    calls = fake_llm(monkeypatch, reply="never")
    ball = first_ball()
    commentary._state["pending"] = commentary.MAX_BACKLOG + 1
    assert commentary.line_for(ball)[1] == "template"
    assert calls == []


def test_schedule_disabled_returns_none():
    assert commentary.schedule("demo", [{"seq": 1}]) is None  # conftest turns it off in tests


def test_schedule_never_blocks(settings, monkeypatch):
    settings.COMMENTARY_ENABLED = True
    done = []

    def slow_process(match_id, balls):
        time.sleep(0.5)  # a slow LLM
        done.append(len(balls))
        with commentary._lock:
            commentary._state["pending"] -= len(balls)

    monkeypatch.setattr(commentary, "process", slow_process)
    t0 = time.monotonic()
    fut = commentary.schedule("demo", [{"seq": 1}, {"seq": 2}])
    assert time.monotonic() - t0 < 0.1  # returned at once
    fut.result(timeout=5)
    assert done == [2] and commentary._state["pending"] == 0


