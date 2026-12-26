import pytest

from matches.scoring import NO_BALL, WIDE, Innings, apply_ball, overs_text, run_rate
from matches.script import SCRIPT, build_script


def play(*balls):
    s = Innings()
    for b in balls:
        s = apply_ball(s, *b)
    return s


def test_wide_adds_one_run_and_is_not_a_legal_ball():
    s = play((0, WIDE))
    assert (s.runs, s.wickets, s.legal_balls) == (1, 0, 0)
    assert overs_text(s.legal_balls) == "0.0"


def test_no_ball_adds_one_plus_bat_runs_and_is_not_legal():
    s = play((4, NO_BALL))
    assert (s.runs, s.legal_balls) == (5, 0)


def test_wide_cannot_have_bat_runs():
    with pytest.raises(ValueError):
        apply_ball(Innings(), 2, WIDE)


def test_wicket_counts_and_is_a_legal_ball():
    s = play((0, None, True))
    assert (s.runs, s.wickets, s.legal_balls) == (0, 1, 1)


def test_over_needs_six_legal_balls_extras_do_not_count():
    balls = [(1,)] * 5 + [(0, WIDE), (0, NO_BALL)]
    s = play(*balls)
    assert overs_text(s.legal_balls) == "0.5"
    s = apply_ball(s, 0)
    assert overs_text(s.legal_balls) == "1.0"
    assert s.runs == 7


def test_run_rate():
    assert run_rate(0, 0) == 0.0
    assert run_rate(45, 30) == 9.0  # 45 runs in 5 overs
    assert run_rate(10, 4) == 15.0  # 10 runs in 0.4 overs


def test_script_is_the_same_every_time():
    assert build_script() == build_script() == SCRIPT


def test_script_scores_match_replaying_every_ball():
    """The stored score after each ball equals a fresh replay of the balls so far (exact to the ball)."""
    state = {}
    for d in SCRIPT:
        s = state.get(d["innings"], Innings())
        s = apply_ball(s, d["runs"], d["extra_type"], d["is_wicket"])
        state[d["innings"]] = s
        assert (d["score"]["runs"], d["score"]["wickets"], d["score"]["legal_balls"]) == (s.runs, s.wickets, s.legal_balls)
        assert d["over"] == (s.legal_balls - (1 if d["is_legal"] else 0)) // 6


def test_script_has_extras_and_wickets_and_ends_correctly():
    kinds = {d["extra_type"] for d in SCRIPT}
    assert {WIDE, NO_BALL} <= kinds
    assert any(d["is_wicket"] for d in SCRIPT)
    first = [d for d in SCRIPT if d["innings"] == 1]
    second = [d for d in SCRIPT if d["innings"] == 2]
    assert first[-1]["score"]["legal_balls"] <= 60
    assert second[0]["score"]["target"] == first[-1]["score"]["runs"] + 1
