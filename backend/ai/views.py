import math

from rest_framework.decorators import api_view
from rest_framework.response import Response

from chat import ratelimit
from chat.views import _get_match, _logged_in

from . import ask as ask_engine

MAX_QUESTION = 300
ASK_LIMIT = 10
ASK_WINDOW = 60.0


@api_view(["POST"])
def ask(request, match_id):
    """POST {question} -> {"answer", "intent", "refused"}. Login required.

    Checks in order: 401 login, 404 match, 400 question, 429 rate limit (10 per minute; caps LLM calls).
    """
    if not _logged_in(request):
        return Response({"detail": "Log in to ask the match."}, status=401)
    match = _get_match(match_id)
    if not match:
        return Response({"detail": "Match not found."}, status=404)
    question = request.data.get("question") if hasattr(request.data, "get") else None
    if not isinstance(question, str) or not question.strip():
        return Response({"detail": "Question is required."}, status=400)
    question = question.strip()
    if len(question) > MAX_QUESTION:
        return Response({"detail": f"Question is longer than {MAX_QUESTION} characters."}, status=400)
    wait = ratelimit.hit(request.user.id, scope="ask", limit=ASK_LIMIT, window=ASK_WINDOW)
    if wait > 0:
        secs = max(1, math.ceil(wait))
        resp = Response(
            {"detail": f"Slow down: {ASK_LIMIT} questions per minute.", "retry_after": secs}, status=429
        )
        resp["Retry-After"] = str(secs)
        return resp
    return Response(ask_engine.answer(match, question))
