import math

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.response import Response

from matches.engine import DEMO_ID, get_demo_match
from matches.models import Match

from . import moderation, ratelimit
from .models import KEEP_PER_MATCH, MAX_LEN, ChatMessage

HISTORY = 50


def chat_group(match_id):
    return f"chat_{match_id}"


def _logged_in(request):
    return bool(request.user and request.user.is_authenticated)  # UNAUTHENTICATED_USER is None in settings


def _get_match(match_id):
    if match_id == DEMO_ID:
        get_demo_match()
    return Match.objects.filter(id=match_id).first()


def _broadcast(match_id, message):
    async_to_sync(get_channel_layer().group_send)(chat_group(match_id), {"type": "chat.message", "message": message})


@api_view(["GET", "POST"])
def chat(request, match_id):
    """GET: last 50 messages, oldest first. POST {text}: send a message (login required).

    POST checks in order: 401 login, 404 match, 400 text, 429 rate limit, 422 moderation.
    The rate limit runs before moderation so spamming blocked messages still costs slots (and LLM calls stay capped).
    """
    match = _get_match(match_id)
    if not match:
        return Response({"detail": "Match not found."}, status=404)
    if request.method == "GET":
        rows = ChatMessage.objects.filter(match=match).select_related("user").order_by("-id")[:HISTORY]
        return Response({"messages": [m.to_dict() for m in reversed(rows)]})

    if not _logged_in(request):
        return Response({"detail": "Log in to chat."}, status=401)
    text = request.data.get("text") if hasattr(request.data, "get") else None
    if not isinstance(text, str) or not text.strip():
        return Response({"detail": "Message text is required."}, status=400)
    text = text.strip()
    if len(text) > MAX_LEN:
        return Response({"detail": f"Message is longer than {MAX_LEN} characters."}, status=400)

    wait = ratelimit.hit(request.user.id)
    if wait > 0:
        secs = max(1, math.ceil(wait))
        resp = Response(
            {"detail": f"Slow down: {ratelimit.LIMIT} messages per {int(ratelimit.WINDOW)} seconds.", "retry_after": secs},
            status=429,
        )
        resp["Retry-After"] = str(secs)
        return resp

    allowed, reason = moderation.check(text)
    if not allowed:
        return Response({"detail": "Message blocked by moderation.", "reason": reason}, status=422)

    with transaction.atomic():
        msg = ChatMessage.objects.create(user=request.user, match=match, text=text)
        ChatMessage.objects.filter(match=match, id__lte=msg.id - KEEP_PER_MATCH).delete()
        data = msg.to_dict()
        transaction.on_commit(lambda: _broadcast(match.id, data))
    return Response({"message": data}, status=201)
