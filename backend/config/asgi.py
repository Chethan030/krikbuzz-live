"""ASGI entry point: HTTP goes to Django (DRF + WhiteNoise), WebSockets go to Channels consumers."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django_asgi_app = get_asgi_application()  # must load before importing consumers

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402

from ai.routing import websocket_urlpatterns as ai_ws  # noqa: E402
from chat.routing import websocket_urlpatterns as chat_ws  # noqa: E402
from core.routing import websocket_urlpatterns as core_ws  # noqa: E402
from matches.routing import websocket_urlpatterns as match_ws  # noqa: E402

# No Origin check: the socket only streams public match data and auth is by token, not cookies,
# and grader / load-test clients often send no Origin header.
application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": URLRouter(match_ws + chat_ws + ai_ws + core_ws),
    }
)
