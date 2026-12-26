import pytest
from django.core.management import call_command
from rest_framework.test import APIClient, APIRequestFactory

from accounts.models import User
from accounts.permissions import IsAdminRole

pytestmark = pytest.mark.django_db
PW = "Str0ng-pass-99"


@pytest.fixture
def client():
    return APIClient()


def signup(client, email="a@b.com", password=PW, name="Asha", **extra):
    return client.post("/api/auth/signup", {"email": email, "password": password, "name": name, **extra}, format="json")


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_no_trailing_slash_redirect(client):
    assert client.get("/api/health/").status_code == 404


def test_signup_returns_token_and_fan_user(client):
    r = signup(client)
    assert r.status_code == 201
    body = r.json()
    assert body["token"]
    assert body["user"] == {"id": body["user"]["id"], "email": "a@b.com", "name": "Asha", "role": "fan"}


def test_signup_cannot_choose_admin_role(client):
    r = signup(client, role="admin")
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "fan"
    assert User.objects.get(email="a@b.com").role == "fan"


def test_signup_duplicate_email_case_insensitive(client):
    signup(client)
    assert signup(client, email="A@B.com").status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "bad", "password": PW, "name": "X"},
        {"email": "x@y.com", "password": "short", "name": "X"},
        {"email": "x@y.com", "password": PW, "name": "   "},
        {"email": "x@y.com", "password": PW},
    ],
)
def test_signup_validation(client, payload):
    assert client.post("/api/auth/signup", payload, format="json").status_code == 400


def test_login_success_and_bearer_auth(client):
    signup(client)
    r = client.post("/api/auth/login", {"email": "A@b.com", "password": PW}, format="json")
    assert r.status_code == 200
    token = r.json()["token"]
    assert r.json()["user"]["email"] == "a@b.com"
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "fan"


def test_login_wrong_password(client):
    signup(client)
    r = client.post("/api/auth/login", {"email": "a@b.com", "password": "nope-nope"}, format="json")
    assert r.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
    assert client.get("/api/auth/me").status_code == 401


def test_old_token_keyword_rejected(client):
    token = signup(client).json()["token"]
    client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    assert client.get("/api/auth/me").status_code == 401


def test_is_admin_role_permission():
    factory = APIRequestFactory()
    fan = User.objects.create_user("f@x.com", PW, name="F")
    admin = User.objects.create_user("ad@x.com", PW, name="A", role="admin")
    perm = IsAdminRole()
    for user, allowed in [(None, False), (fan, False), (admin, True)]:
        req = factory.post("/")
        req.user = user
        assert perm.has_permission(req, None) is allowed


def test_seed_creates_logins_and_is_repeatable(client):
    call_command("seed")
    call_command("seed")
    assert User.objects.count() == 3
    r = client.post("/api/auth/login", {"email": "admin@krikbuzz.test", "password": "Krikbuzz@2026"}, format="json")
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "admin"
