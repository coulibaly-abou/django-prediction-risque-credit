"""Historique des prédictions enregistrées en base."""

from django.db import models


class Prediction(models.Model):
    class RiskLevel(models.TextChoices):
        FAIBLE = "faible", "Faible"
        MODERE = "modere", "Modéré"
        ELEVE = "eleve", "Élevé"

    class Source(models.TextChoices):
        WEB = "web", "Interface web"
        API = "api", "API"

    created_at = models.DateTimeField("date", auto_now_add=True)
    inputs = models.JSONField("données du demandeur")
    probability = models.FloatField("probabilité de défaut")
    risk_level = models.CharField("niveau de risque", max_length=10, choices=RiskLevel.choices)
    decision = models.CharField("décision", max_length=100)
    model_name = models.CharField("modèle", max_length=100)
    source = models.CharField("source", max_length=10, choices=Source.choices, default=Source.WEB)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "prédiction"
        verbose_name_plural = "prédictions"

    def __str__(self) -> str:
        return f"#{self.pk} – {self.probability:.0%} ({self.get_risk_level_display()})"

    @property
    def probability_percent(self) -> float:
        return round(self.probability * 100, 1)
