"""Chargement du modèle entraîné et calcul d'une prédiction."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd
from django.conf import settings
from sklearn.pipeline import Pipeline

from credit.features import FEATURE_COLUMNS
from credit.ml.training import METRICS_FILENAME, MODEL_FILENAME

LOW_RISK_LIMIT = 0.30
HIGH_RISK_LIMIT = 0.50


class ModelNotTrainedError(Exception):
    """Aucun modèle entraîné n'a été trouvé."""


@dataclass(frozen=True)
class PredictionResult:
    probability: float
    risk_level: str  # "faible", "modere" ou "eleve"
    decision: str


def risk_level_for(probability: float) -> str:
    if probability < LOW_RISK_LIMIT:
        return "faible"
    if probability < HIGH_RISK_LIMIT:
        return "modere"
    return "eleve"


DECISIONS = {
    "faible": "Crédit accordé",
    "modere": "Dossier à étudier par un conseiller",
    "eleve": "Crédit refusé",
}


@lru_cache(maxsize=4)
def _load_pipeline(model_path: str, modified_at: float) -> Pipeline:
    # `modified_at` fait partie de la clé du cache : un nouvel entraînement est rechargé.
    return joblib.load(model_path)


def load_pipeline() -> Pipeline:
    model_path = Path(settings.ARTIFACTS_DIR) / MODEL_FILENAME
    if not model_path.exists():
        raise ModelNotTrainedError(
            "Aucun modèle entraîné. Lancez `python manage.py train_model`."
        )
    return _load_pipeline(str(model_path), model_path.stat().st_mtime)


def load_metrics() -> dict | None:
    metrics_path = Path(settings.ARTIFACTS_DIR) / METRICS_FILENAME
    if not metrics_path.exists():
        return None
    return json.loads(metrics_path.read_text(encoding="utf-8"))


def predict(applicant: dict) -> PredictionResult:
    """Probabilité de défaut pour un demandeur (dictionnaire variable -> valeur)."""
    missing = [column for column in FEATURE_COLUMNS if column not in applicant]
    if missing:
        raise ValueError(f"Variables manquantes : {', '.join(missing)}")
    row = pd.DataFrame([{column: applicant[column] for column in FEATURE_COLUMNS}])
    probability = float(load_pipeline().predict_proba(row)[0, 1])
    level = risk_level_for(probability)
    return PredictionResult(
        probability=round(probability, 4), risk_level=level, decision=DECISIONS[level]
    )
