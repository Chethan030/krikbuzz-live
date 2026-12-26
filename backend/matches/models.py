from django.db import models


class Match(models.Model):
    """A match. The demo match has id "demo". The simulator's position lives here, so a restart resumes."""

    id = models.CharField(primary_key=True, max_length=32)
    team_a = models.CharField(max_length=60)
    team_b = models.CharField(max_length=60)
    current_cycle = models.PositiveIntegerField(default=1)
    script_pos = models.PositiveIntegerField(default=0)  # index of the next scripted ball
    last_seq = models.PositiveBigIntegerField(default=0)  # never resets, even across cycles

    def __str__(self):
        return f"{self.id}: {self.team_a} v {self.team_b}"


class Ball(models.Model):
    """One delivery. seq is unique per match and only grows. The score after this ball is stored on it."""

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="balls")
    seq = models.PositiveBigIntegerField()
    cycle = models.PositiveIntegerField()
    innings = models.PositiveSmallIntegerField()
    over = models.PositiveSmallIntegerField()  # 0-based, the number before the dot in "3.4"
    ball_in_over = models.PositiveSmallIntegerField()  # legal balls so far in this over (wides/no-balls repeat it)
    batting = models.CharField(max_length=60)
    batter = models.CharField(max_length=60)
    bowler = models.CharField(max_length=60)
    runs = models.PositiveSmallIntegerField(default=0)  # off the bat
    extras = models.PositiveSmallIntegerField(default=0)
    extra_type = models.CharField(max_length=10, blank=True, default="")  # "", "wide", "noball"
    is_legal = models.BooleanField(default=True)
    is_wicket = models.BooleanField(default=False)
    ends_over = models.BooleanField(default=False)  # last ball of its over: predictions for it get scored
    commentary = models.TextField(blank=True, default="")
    score_runs = models.PositiveIntegerField()
    score_wickets = models.PositiveSmallIntegerField()
    score_legal_balls = models.PositiveSmallIntegerField()
    target = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["seq"]
        constraints = [models.UniqueConstraint(fields=["match", "seq"], name="uniq_ball_seq_per_match")]
        indexes = [models.Index(fields=["match", "cycle"])]

    def to_message(self):
        """The JSON shape sent over REST and WebSocket. Always has "type": "ball" and an integer "seq"."""
        from .scoring import overs_text, run_rate

        return {
            "type": "ball",
            "seq": self.seq,
            "match_id": self.match_id,
            "cycle": self.cycle,
            "innings": self.innings,
            "over": self.over,
            "ball_in_over": self.ball_in_over,
            "batting": self.batting,
            "batter": self.batter,
            "bowler": self.bowler,
            "runs": self.runs,
            "extras": self.extras,
            "extra_type": self.extra_type or None,
            "is_legal": self.is_legal,
            "is_wicket": self.is_wicket,
            "ends_over": self.ends_over,
            "total_runs": self.runs + self.extras,
            "commentary": self.commentary,
            "score": {
                "runs": self.score_runs,
                "wickets": self.score_wickets,
                "legal_balls": self.score_legal_balls,
                "overs": overs_text(self.score_legal_balls),
                "run_rate": run_rate(self.score_runs, self.score_legal_balls),
                "target": self.target,
            },
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
