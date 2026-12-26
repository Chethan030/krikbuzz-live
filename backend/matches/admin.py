from django.contrib import admin

from .models import Ball, Match

admin.site.register(Match)


@admin.register(Ball)
class BallAdmin(admin.ModelAdmin):
    list_display = ("seq", "match", "cycle", "innings", "over", "ball_in_over", "runs", "extra_type", "is_wicket")
    list_filter = ("match", "cycle", "innings")
