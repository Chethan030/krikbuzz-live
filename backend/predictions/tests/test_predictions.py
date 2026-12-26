import pytest
from rest_framework.test import APIClient

from accounts.models import User
from matches.engine import KEEP_CYCLES, advance, get_demo_match
from matches.models import Match
from matches.script import OVER_START, OVERS, SCRIPT
from predictions.models import Prediction, Score
from predictions.service import bucket_for, open_over, points_for, score_over

pytestmark = pytest.mark.django_db
PW = "Str0ng-pass-99"
URL = "/api/matches/demo/predictions"


def fan(email="fan@t.com", name="Fan"):
    User.objects.create_user(email, PW, name=name, role="fan")
    c = APIClient()
    token = c.post("/api/auth/login", {"email": email, "password": PW}, format="json").json()["token"]
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return c


def to_over_start(key):
    """Bowl balls until `key` is about to start (its first ball is next)."""
    m = get_demo_match()
    advance("demo", OVER_START[key] - m.script_pos)


def over_runs(key):
    return sum(d["runs"] + d["extras"] for d in SCRIPT if (d["innings"], d["over"]) == key)


def predict(c, innings, over, bucket="6-10"):
    return c.post(URL, {"innings": innings, "over": over, "bucket": bucket}, format="json")


# ---- pure rules ----

def test_buckets_and_points():
    assert [bucket_for(r) for r in (0, 5, 6, 10, 11, 30)] == ["0-5", "0-5", "6-10", "6-10", "11+", "11+"]
    assert points_for("6-10", "6-10") == 10
    assert points_for("0-5", "6-10") == 3 and points_for("11+", "6-10") == 3
    assert points_for("0-5", "11+") == 0


def test_script_marks_one_over_end_per_over():
    assert sum(d["ends_over"] for d in SCRIPT) == len(OVERS)
    assert SCRIPT[-1]["ends_over"]


def test_open_over_before_start_is_first_over():
    assert open_over(get_demo_match()) == (1, 1, 0)


def test_open_over_mid_over_is_the_following_over():
    advance("demo", 1)
    assert open_over(Match.objects.get(id="demo")) == (1, *OVERS[1])


def test_open_over_wraps_to_next_cycle_during_last_over():
    advance("demo", OVER_START[OVERS[-1]] + 1)
    assert open_over(Match.objects.get(id="demo")) == (2, *OVERS[0])


# ---- API ----

def test_get_shows_open_over_to_anyone():
    r = APIClient().get(URL)
    assert r.status_code == 200
    assert r.json() == {"open": {"cycle": 1, "innings": 1, "over": 0}, "predictions": []}


def test_predict_next_over_is_created():
    c = fan()
    r = predict(c, 1, 0)
    assert r.status_code == 201
    assert r.json()["prediction"]["cycle"] == 1 and r.json()["prediction"]["status"] == "pending"
    assert c.get(URL).json()["predictions"][0]["bucket"] == "6-10"


def test_duplicate_prediction_is_409_and_not_stored_twice():
    c = fan()
    assert predict(c, 1, 0).status_code == 201
    r = predict(c, 1, 0, "0-5")
    assert r.status_code == 409 and "already" in r.json()["detail"]
    assert Prediction.objects.count() == 1 and Prediction.objects.get().bucket == "6-10"


def test_late_prediction_after_over_started_is_409():
    c = fan()
    advance("demo", 1)  # first ball of over 0 bowled: over 0 is locked
    r = predict(c, 1, 0)
    assert r.status_code == 409 and "locked" in r.json()["detail"]
    assert Prediction.objects.count() == 0


def test_late_prediction_for_old_over_is_409():
    c = fan()
    to_over_start(OVERS[3])
    assert predict(c, *OVERS[1]).status_code == 409


def test_future_over_is_400():
    c = fan()
    r = predict(c, *OVERS[2])
    assert r.status_code == 400 and "next over" in r.json()["detail"]


@pytest.mark.parametrize(
    "body",
    [
        {"innings": 1, "over": 0, "bucket": "7"},
        {"innings": 1, "over": 0},
        {"innings": "x", "over": 0, "bucket": "0-5"},
        {"innings": 3, "over": 0, "bucket": "0-5"},
        {"innings": True, "over": 0, "bucket": "0-5"},
    ],
)
def test_bad_body_is_400(body):
    assert fan().post(URL, body, format="json").status_code == 400


def test_anonymous_cannot_predict():
    assert predict(APIClient(), 1, 0).status_code == 401


def test_unknown_match_is_404():
    assert fan().post("/api/matches/nope/predictions", {"innings": 1, "over": 0, "bucket": "0-5"}, format="json").status_code == 404


# ---- scoring ----

def test_over_end_scores_exact_adjacent_and_miss():
    key = OVERS[0]
    actual = bucket_for(over_runs(key))
    order = ["0-5", "6-10", "11+"]
    i = order.index(actual)
    adjacent = order[i + 1] if i + 1 < 3 else order[i - 1]
    miss = [b for b in order if abs(order.index(b) - i) == 2]
    fans = {"exact": (fan("a@t.com", "A"), actual), "adj": (fan("b@t.com", "B"), adjacent)}
    if miss:
        fans["miss"] = (fan("c@t.com", "C"), miss[0])
    for c, b in fans.values():
        assert predict(c, *key, b).status_code == 201

    advance("demo", OVER_START[OVERS[1]])  # bowl the whole first over
    pts = {p.user.name: p.points for p in Prediction.objects.select_related("user")}
    assert pts["A"] == 10 and pts["B"] == 3
    if miss:
        assert pts["C"] == 0
    assert Prediction.objects.get(user__name="A").over_runs == over_runs(key)

    board = APIClient().get("/api/matches/demo/leaderboard").json()["leaderboard"]
    assert [r["name"] for r in board][:2] == ["A", "B"]
    assert board[0] == {"rank": 1, "user_id": board[0]["user_id"], "name": "A", "points": 10, "predictions": 1, "exact": 1}


def test_prediction_not_scored_before_over_ends():
    c = fan()
    predict(c, 1, 0)
    advance("demo", OVER_START[OVERS[1]] - 1)  # one ball short
    assert Prediction.objects.get().points is None
    assert Score.objects.count() == 0


def test_scoring_is_idempotent():
    c = fan()
    predict(c, 1, 0, bucket_for(over_runs(OVERS[0])))
    advance("demo", OVER_START[OVERS[1]])
    m = Match.objects.get(id="demo")
    assert score_over(m, 1, *OVERS[0]) == 0  # second run finds nothing left to score
    assert Score.objects.get().points == 10


def test_leaderboard_me_and_order():
    a, b = fan("a@t.com", "A"), fan("b@t.com", "B")
    actual = bucket_for(over_runs(OVERS[0]))
    wrong = "11+" if actual == "0-5" else "0-5"
    predict(a, 1, 0, wrong)
    predict(b, 1, 0, actual)
    advance("demo", OVER_START[OVERS[1]])
    r = a.get("/api/matches/demo/leaderboard").json()
    assert r["leaderboard"][0]["name"] == "B"
    assert r["me"]["rank"] == 2
    assert APIClient().get("/api/matches/demo/leaderboard").json()["me"] is None


def test_predict_next_cycle_first_over_during_last_over():
    c = fan()
    advance("demo", OVER_START[OVERS[-1]] + 1)
    r = predict(c, *OVERS[0])
    assert r.status_code == 201 and r.json()["prediction"]["cycle"] == 2
    advance("demo", len(SCRIPT) - OVER_START[OVERS[-1]] - 1 + OVER_START[OVERS[1]])
    assert Prediction.objects.get().points is not None


def test_pruning_old_cycles_keeps_points():
    c = fan()
    predict(c, 1, 0, bucket_for(over_runs(OVERS[0])))
    advance("demo", len(SCRIPT) * KEEP_CYCLES + 1)  # cycle 1 is pruned
    assert Prediction.objects.count() == 0
    assert Score.objects.get().points == 10
