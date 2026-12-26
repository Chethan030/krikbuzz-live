from django.db import IntegrityError, transaction
from rest_framework.decorators import api_view
from rest_framework.response import Response

from matches.engine import DEMO_ID, get_demo_match
from matches.models import Match

from .models import BUCKETS, Prediction, Score
from .service import check_target, leaderboard, open_over


def _logged_in(request):
    return bool(request.user and request.user.is_authenticated)  # UNAUTHENTICATED_USER is None in settings


def _get_match(match_id):
    if match_id == DEMO_ID:
        get_demo_match()
    return Match.objects.filter(id=match_id).first()


def _open_dict(match):
    cycle, innings, over = open_over(match)
    return {"cycle": cycle, "innings": innings, "over": over}


@api_view(["GET", "POST"])
def predictions(request, match_id):
    """GET: the open over, plus my recent predictions if logged in.
    POST {innings, over, bucket}: predict the next over. Login required."""
    match = _get_match(match_id)
    if not match:
        return Response({"detail": "Match not found."}, status=404)
    if request.method == "GET":
        mine = []
        if _logged_in(request):
            mine = [p.to_dict() for p in Prediction.objects.filter(user=request.user, match=match).order_by("-id")[:10]]
        return Response({"open": _open_dict(match), "predictions": mine})

    if not _logged_in(request):
        return Response({"detail": "Log in to predict."}, status=401)
    data = request.data if isinstance(request.data, dict) else {}
    bucket = data.get("bucket")
    try:
        innings, over = int(data.get("innings")), int(data.get("over"))
    except (TypeError, ValueError):
        return Response({"detail": "innings and over must be integers."}, status=400)
    if bucket not in BUCKETS or isinstance(data.get("innings"), bool) or isinstance(data.get("over"), bool):
        return Response({"detail": f"bucket must be one of {', '.join(BUCKETS)}."}, status=400)

    try:
        with transaction.atomic():
            # Same row lock as engine.advance(): no ball can be bowled between our check and our insert,
            # so an over can never start "during" a prediction.
            match = Match.objects.select_for_update().get(pk=match.pk)
            cycle, err = check_target(match, innings, over)
            if err:
                return Response({"detail": err[1]}, status=err[0])
            p = Prediction.objects.create(
                user=request.user, match=match, cycle=cycle, innings=innings, over=over, bucket=bucket
            )
    except IntegrityError:  # the database unique constraint: second prediction for the same over
        return Response({"detail": "You already predicted this over."}, status=409)
    return Response({"prediction": p.to_dict()}, status=201)


@api_view(["GET"])
def match_leaderboard(request, match_id):
    match = _get_match(match_id)
    if not match:
        return Response({"detail": "Match not found."}, status=404)
    me = None
    if _logged_in(request):
        s = Score.objects.filter(match=match, user=request.user).first()
        if s:
            rank = Score.objects.filter(match=match, points__gt=s.points).count() + 1
            me = {"rank": rank, "points": s.points, "predictions": s.predictions, "exact": s.exact}
    return Response({"leaderboard": leaderboard(match), "me": me})
