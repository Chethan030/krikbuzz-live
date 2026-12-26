from django.db import models


class CommentaryCache(models.Model):
    """One LLM commentary line per distinct ball content (hash of the ball's facts).

    The demo replays the same seeded balls every loop, so after the first loop every ball is a cache hit
    and the LLM is not called again. Only LLM lines that passed the checks are stored, never templates.
    """

    key = models.CharField(max_length=64, primary_key=True)  # sha256 hex of the ball facts
    text = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.text
