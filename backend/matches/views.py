from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.permissions import IsAdminRole
from ai import commentary

from .engine import DEMO_ID, advance, broadcast_sync, get_demo_match
from .models import Ball, Match
from .script import OVERS_PER_INNINGS


def match_summary(match):
    last = match.balls.order_by("-seq").first()
    return {
        "id": match.id,
        "team_a": match.team_a,
        "team_b": match.team_b,
        "cycle": match.current_cycle,
        "overs_per_innings": OVERS_PER_INNINGS,  # lets the scorecard show balls left and required rate
        "last_seq": match.last_seq,
        "last_ball": last.to_message() if last else None,
    }


@api_view(["GET"])
def match_list(request):
    get_demo_match()  # the demo match always exists
    return Response({"matches": [match_summary(m) for m in Match.objects.order_by("id")]})


@api_view(["GET"])
def match_detail(request, match_id):
    match = Match.objects.filter(id=match_id).first()
    if not match:
        return Response({"detail": "Match not found."}, status=404)
    return Response(match_summary(match))


@api_view(["GET"])
def ball_list(request, match_id):
    """Every stored ball with seq > since, oldest first."""
    try:
        since = int(request.query_params.get("since", 0))
    except ValueError:
        return Response({"detail": "since must be an integer."}, status=400)
    if not Match.objects.filter(id=match_id).exists():
        return Response({"detail": "Match not found."}, status=404)
    balls = Ball.objects.filter(match_id=match_id, seq__gt=since).order_by("seq")
    return Response({"balls": [b.to_message() for b in balls]})


@api_view(["POST"])
@permission_classes([IsAdminRole])
def simulate(request, match_id):
    """Admin only: bowl the next scripted ball(s) right now. Body (optional): {"count": 1..30}."""
    if match_id != DEMO_ID:
        return Response({"detail": "Only the demo match can be simulated."}, status=404)
    try:
        count = int((request.data or {}).get("count", 1))
    except (TypeError, ValueError, AttributeError):
        return Response({"detail": "count must be an integer."}, status=400)
    if not 1 <= count <= 30:
        return Response({"detail": "count must be between 1 and 30."}, status=400)
    msgs = advance(match_id, count)
    broadcast_sync(match_id, msgs)
    commentary.schedule(match_id, msgs)
    return Response({"balls": msgs}, status=status.HTTP_201_CREATED)
