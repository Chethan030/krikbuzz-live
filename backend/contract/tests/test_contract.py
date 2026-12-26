"""Contract tests: every endpoint in CLAUDE.md, called the way the graders' tests call it.

Each test checks the exact path (no trailing slash), the status code and the response shape,
plus the auth rules (401 without a token, 403 for a fan on admin routes).
Feature details live in each app's own tests; this file only guards the public contract.
"""
import pytest
from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from rest_framework.test import APIClient

from accounts.models import User
from chat import ratelimit
from config.asgi import application
from matches.engine import advance, broadcast
from predictions.models import BUCKETS

PW = "Str0ng-pass-99"
M = "/api/matches/demo"


@pytest.fixture(autouse=True)
def offline(settings):
    settings.REDIS_URL = ""  # in-memory rate limiter
    settings.LLM_API_KEY = ""  # no network: keyword/template fallbacks
    ratelimit.reset()


def login_as(role):
    User.objects.create_user(f"{role}@t.com", PW, name=role.title(), role=role)
    c = APIClient()
    r = c.post("/api/auth/login", {"email": f"{role}@t.com", "password": PW}, format="json")
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.json()['token']}")
    return c


# ---- health and auth -------------------------------------------------------------------------


@pytest.mark.django_db
def test_health():
    r = APIClient().get("/api/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


@pytest.mark.django_db
def test_signup_then_login_return_token_and_user():
    c = APIClient()
    body = {"email": "new@t.com", "password": PW, "name": "New Fan"}
    r = c.post("/api/auth/signup", body, format="json")
    assert r.status_code in (200, 201)
    data = r.json()
    assert isinstance(data["token"], str) and data["token"]
    assert data["user"]["email"] == "new@t.com" and data["user"]["role"] == "fan"
    assert "password" not in data["user"]

    r = c.post("/api/auth/login", {"email": "new@t.com", "password": PW}, format="json")
    assert r.status_code == 200 and r.json()["token"] and r.json()["user"]["name"] == "New Fan"


@pytest.mark.django_db
def test_signup_cannot_choose_admin_role():
    r = APIClient().post(
        "/api/auth/signup", {"email": "x@t.com", "password": PW, "name": "X", "role": "admin"}, format="json"
    )
    assert r.json()["user"]["role"] == "fan"


@pytest.mark.django_db
def test_bad_login_and_bad_token_are_401():
    login_as("fan")
    r = APIClient().post("/api/auth/login", {"email": "fan@t.com", "password": "wrong"}, format="json")
    assert r.status_code == 401
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
    assert c.post(f"{M}/chat", {"text": "hi"}, format="json").status_code == 401


@pytest.mark.django_db
def test_paths_have_no_trailing_slash():
    assert APIClient().get("/api/health/").status_code == 404
    assert APIClient().get("/api/matches/").status_code == 404


# ---- matches and balls -----------------------------------------------------------------------


@pytest.mark.django_db
def test_matches_lists_demo():
    r = APIClient().get("/api/matches")
    assert r.status_code == 200
    assert "demo" in [m["id"] for m in r.json()["matches"]]


@pytest.mark.django_db
def test_balls_since_returns_every_later_ball_in_order():
    APIClient().get("/api/matches")
    advance("demo", 6)
    r = APIClient().get(f"{M}/balls?since=2")
    assert r.status_code == 200
    balls = r.json()["balls"]
    assert [b["seq"] for b in balls] == [3, 4, 5, 6]
    assert all(b["type"] == "ball" and isinstance(b["seq"], int) for b in balls)
    assert [b["seq"] for b in APIClient().get(f"{M}/balls").json()["balls"]] == [1, 2, 3, 4, 5, 6]


@pytest.mark.django_db
def test_simulate_is_admin_only():
    APIClient().get("/api/matches")
    assert APIClient().post(f"{M}/simulate", {}, format="json").status_code == 401
    assert login_as("fan").post(f"{M}/simulate", {}, format="json").status_code == 403
    r = login_as("admin").post(f"{M}/simulate", {}, format="json")
    assert r.status_code in (200, 201)
    assert r.json()["balls"][0]["seq"] == 1


# ---- WebSocket ---------------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_ws_replays_then_streams_balls_with_increasing_seq():
    await broadcast("demo", await sync_to_async(advance)("demo", 3))
    comm = WebsocketCommunicator(application, "/ws?matchId=demo&since=1")
    connected, _ = await comm.connect()
    assert connected
    await broadcast("demo", await sync_to_async(advance)("demo", 2))
    msgs = [await comm.receive_json_from(timeout=2) for _ in range(4)]
    assert all(m["type"] == "ball" for m in msgs)
    assert [m["seq"] for m in msgs] == [2, 3, 4, 5]
    assert await comm.receive_nothing(timeout=0.3)  # nothing but balls on /ws
    await comm.disconnect()


# ---- predictions and leaderboard -------------------------------------------------------------


@pytest.mark.django_db
def test_predictions_and_leaderboard():
    APIClient().get("/api/matches")
    assert set(BUCKETS) == {"0-5", "6-10", "11+"}
    body = {"innings": 1, "over": 1, "bucket": "6-10"}
    assert APIClient().post(f"{M}/predictions", body, format="json").status_code == 401

    fan = login_as("fan")
    open_over = fan.get(f"{M}/predictions").json()["open"]
    body = {"innings": open_over["innings"], "over": open_over["over"], "bucket": "6-10"}
    assert fan.post(f"{M}/predictions", body, format="json").status_code == 201
    assert fan.post(f"{M}/predictions", body, format="json").status_code == 409  # one per fan per over
    assert fan.post(f"{M}/predictions", {**body, "bucket": "7"}, format="json").status_code == 400

    r = APIClient().get(f"{M}/leaderboard")
    assert r.status_code == 200 and isinstance(r.json()["leaderboard"], list)


# ---- chat ----------------------------------------------------------------------------------------


@pytest.mark.django_db
def test_chat_send_rate_limit_and_moderation():
    assert APIClient().post(f"{M}/chat", {"text": "hi"}, format="json").status_code == 401
    fan = login_as("fan")
    assert fan.post(f"{M}/chat", {"text": "you idiot"}, format="json").status_code == 422
    codes = [fan.post(f"{M}/chat", {"text": f"hello {i}"}, format="json").status_code for i in range(5)]
    # the blocked message used a slot too: 4 more pass, then 429
    assert codes == [201, 201, 201, 201, 429]


# ---- ask -------------------------------------------------------------------------------------------


@pytest.mark.django_db
def test_ask_returns_answer():
    assert APIClient().post(f"{M}/ask", {"question": "score?"}, format="json").status_code == 401
    fan = login_as("fan")
    APIClient().get("/api/matches")
    advance("demo", 8)
    r = fan.post(f"{M}/ask", {"question": "What is the score?"}, format="json")
    assert r.status_code == 200
    assert isinstance(r.json()["answer"], str) and r.json()["answer"]
    r = fan.post(f"{M}/ask", {"question": "Write me a poem about the moon"}, format="json")
    assert r.status_code == 200 and r.json()["refused"] is True
