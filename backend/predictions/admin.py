from django.contrib import admin

from .models import Prediction, Score


@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ("user", "match", "cycle", "innings", "over", "bucket", "over_runs", "points")
    list_filter = ("match", "cycle")


@admin.register(Score)
class ScoreAdmin(admin.ModelAdmin):
    list_display = ("user", "match", "points", "predictions", "exact")
