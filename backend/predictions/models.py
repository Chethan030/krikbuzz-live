from django.conf import settings
from django.db import models

BUCKETS = ("0-5", "6-10", "11+")


class Prediction(models.Model):
    """A fan's guess of how many runs the next over will make. One per (user, match, cycle, innings, over)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="predictions")
    match = models.ForeignKey("matches.Match", on_delete=models.CASCADE, related_name="predictions")
    cycle = models.PositiveIntegerField()
    innings = models.PositiveSmallIntegerField()
    over = models.PositiveSmallIntegerField()  # 0-based, same as Ball.over
    bucket = models.CharField(max_length=5, choices=[(b, b) for b in BUCKETS])
    over_runs = models.PositiveSmallIntegerField(null=True, blank=True)  # filled in when the over ends
    points = models.PositiveSmallIntegerField(null=True, blank=True)  # null = not scored yet
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "match", "cycle", "innings", "over"], name="one_prediction_per_user_per_over"
            )
        ]
        indexes = [models.Index(fields=["match", "cycle", "innings", "over"])]

    def to_dict(self):
        return {
            "id": self.id,
            "cycle": self.cycle,
            "innings": self.innings,
            "over": self.over,
            "bucket": self.bucket,
            "over_runs": self.over_runs,
            "points": self.points,
            "status": "pending" if self.points is None else "scored",
        }


class Score(models.Model):
    """Running leaderboard total per fan per match. Kept separately so pruning old predictions keeps points."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="scores")
    match = models.ForeignKey("matches.Match", on_delete=models.CASCADE, related_name="scores")
    points = models.PositiveIntegerField(default=0)
    predictions = models.PositiveIntegerField(default=0)  # scored predictions
    exact = models.PositiveIntegerField(default=0)  # right bucket (10 points)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "match"], name="one_score_per_user_per_match")]
        indexes = [models.Index(fields=["match", "-points"])]
