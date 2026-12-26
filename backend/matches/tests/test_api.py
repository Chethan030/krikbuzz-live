import pytest
from rest_framework.test import APIClient

from accounts.models import User
from matches.engine import KEEP_CYCLES, advance
from matches.models import Ball, Match
from matches.script import SCRIPT

pytestmark = pytest.mark.django_db
PW = "Str0ng-pass-99"


def client_for(role=None):
    c = APIClient()
    if role:
        User.objects.create_user(f"{role}@t.com", PW, name=role, role=role)
        token = c.post("/api/auth/login", {"email": f"{role}@t.com", "password": PW}, format="json").json()["token"]
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return c


def test_matches_list_includes_demo():
    r = APIClient().get("/api/matches")
    assert r.status_code == 200
    demo = r.json()["matches"][0]
    assert demo["id"] == "demo" and demo["last_seq"] == 0 and demo["last_ball"] is None
    assert demo["overs_per_innings"] == 10


def test_advance_gives_increasing_seq_and_ball_shape():
    msgs = advance("demo", 3)
    assert [m["seq"] for m in msgs] == [1, 2, 3]
    m = msgs[0]
    assert m["type"] == "ball" and isinstance(m["seq"], int)
    assert m["cycle"] == 1 and m["innings"] == 1 and m["commentary"]
    assert m["score"]["overs"] == "0.1" or not m["is_legal"]


def test_balls_since_returns_every_later_ball_in_order():
    advance("demo", 10)
    c = APIClient()
    assert [b["seq"] for b in c.get("/api/matches/demo/balls?since=0").json()["balls"]] == list(range(1, 11))
    assert [b["seq"] for b in c.get("/api/matches/demo/balls?since=7").json()["balls"]] == [8, 9, 10]
    assert c.get("/api/matches/demo/balls?since=10").json() == {"balls": []}
    assert [b["seq"] for b in c.get("/api/matches/demo/balls").json()["balls"]][0] == 1


def test_balls_since_bad_input():
    advance("demo", 1)
    c = APIClient()
    assert c.get("/api/matches/demo/balls?since=abc").status_code == 400
    assert c.get("/api/matches/nope/balls?since=0").status_code == 404
    assert c.get("/api/matches/demo/balls/?since=0").status_code == 404  # no trailing slash


def test_loop_keeps_seq_growing_and_repeats_same_balls_in_new_cycle():
    n = len(SCRIPT)
    advance("demo", n + 2)
    c1 = list(Ball.objects.filter(cycle=1).order_by("seq"))
    c2 = list(Ball.objects.filter(cycle=2).order_by("seq"))
    assert len(c1) == n and len(c2) == 2
    assert c2[0].seq == n + 1  # seq never resets
    assert (c2[0].runs, c2[0].extra_type, c2[0].is_wicket, c2[0].batter) == (c1[0].runs, c1[0].extra_type, c1[0].is_wicket, c1[0].batter)
    assert c2[0].score_runs == c1[0].score_runs  # new innings score starts again
    assert Match.objects.get(id="demo").current_cycle == 2


def test_old_cycles_are_pruned():
    advance("demo", len(SCRIPT) * KEEP_CYCLES + 1)
    assert Match.objects.get(id="demo").current_cycle == KEEP_CYCLES + 1
    assert not Ball.objects.filter(cycle=1).exists()
    assert Ball.objects.filter(cycle=2).exists()


def test_simulate_is_admin_only():
    assert client_for().post("/api/matches/demo/simulate").status_code == 401
    assert client_for("fan").post("/api/matches/demo/simulate").status_code == 403
    assert Ball.objects.count() == 0


def test_admin_simulate_adds_balls():
    c = client_for("admin")
    r = c.post("/api/matches/demo/simulate", {"count": 4}, format="json")
    assert r.status_code == 201
    assert [b["seq"] for b in r.json()["balls"]] == [1, 2, 3, 4]
    r = c.post("/api/matches/demo/simulate")
    assert [b["seq"] for b in r.json()["balls"]] == [5]
    assert c.post("/api/matches/demo/simulate", {"count": 99}, format="json").status_code == 400
    assert c.post("/api/matches/other/simulate").status_code == 404
