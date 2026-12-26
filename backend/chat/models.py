from django.conf import settings
from django.db import models

MAX_LEN = 280
KEEP_PER_MATCH = 500  # older messages are pruned so the table stays small during the long demo


class ChatMessage(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    match = models.ForeignKey("matches.Match", on_delete=models.CASCADE, related_name="chat_messages")
    text = models.CharField(max_length=MAX_LEN)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["match", "-id"])]

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.user.name or self.user.email.split("@")[0],
            "text": self.text,
            "created_at": self.created_at.isoformat(),
        }
