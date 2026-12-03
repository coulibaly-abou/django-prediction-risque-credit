"""Administration Django : consultation de l'historique des prédictions."""

from django.contrib import admin

from credit.models import Prediction


@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ("id", "created_at", "probability", "risk_level", "decision", "model_name", "source")
    list_filter = ("risk_level", "source", "model_name")
    date_hierarchy = "created_at"
    readonly_fields = [field.name for field in Prediction._meta.fields]
