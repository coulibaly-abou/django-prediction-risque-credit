"""Logique métier partagée entre l'interface web et l'API."""

from pathlib import Path

import pandas as pd
from django.conf import settings
from django.db.models import Count

from credit.features import (
    CATEGORICAL_BY_NAME,
    DEFAULT_LABEL,
    FEATURE_COLUMNS,
    FEATURE_LABELS,
    TARGET_COLUMN,
)
from credit.ml.data import DATASET_FILENAME, DatasetError, load_dataset
from credit.ml.predictor import load_metrics, predict
from credit.models import Prediction


def create_prediction(applicant: dict, source: str) -> Prediction:
    """Calcule la prédiction et l'enregistre dans l'historique."""
    inputs = {column: applicant[column] for column in FEATURE_COLUMNS}
    result = predict(inputs)
    metrics = load_metrics() or {}
    return Prediction.objects.create(
        inputs=inputs,
        probability=result.probability,
        risk_level=result.risk_level,
        decision=result.decision,
        model_name=metrics.get("model_name", "inconnu"),
        source=source,
    )


def describe_inputs(inputs: dict) -> list[tuple[str, str]]:
    """(libellé français, valeur lisible) pour chaque variable saisie."""
    rows = []
    for column in FEATURE_COLUMNS:
        value = inputs.get(column, "")
        feature = CATEGORICAL_BY_NAME.get(column)
        display = feature.label_for(value) if feature else str(value)
        rows.append((FEATURE_LABELS[column], display))
    return rows


def default_rate_by(frame: pd.DataFrame, column: str) -> list[dict]:
    """Taux de défaut observé pour chaque modalité d'une variable catégorielle."""
    feature = CATEGORICAL_BY_NAME[column]
    is_default = frame[TARGET_COLUMN] == DEFAULT_LABEL
    grouped = is_default.groupby(frame[column]).agg(["count", "mean"])
    rows = [
        {
            "label": feature.label_for(value),
            "count": int(stats["count"]),
            "default_rate": round(float(stats["mean"]) * 100, 1),
        }
        for value, stats in grouped.iterrows()
    ]
    return sorted(rows, key=lambda row: row["default_rate"], reverse=True)


def dataset_overview() -> dict | None:
    """Statistiques descriptives du jeu de données, ou None s'il n'est pas téléchargé."""
    try:
        frame = load_dataset(Path(settings.DATA_DIR) / DATASET_FILENAME)
    except DatasetError:
        return None
    return {
        "n_rows": len(frame),
        "default_rate": round(float((frame[TARGET_COLUMN] == DEFAULT_LABEL).mean()) * 100, 1),
        "by_purpose": default_rate_by(frame, "purpose"),
        "by_status": default_rate_by(frame, "status"),
        "by_credit_history": default_rate_by(frame, "credit_history"),
    }


def predictions_overview() -> dict:
    """Répartition des prédictions déjà réalisées par niveau de risque."""
    counts = dict(
        Prediction.objects.values_list("risk_level").annotate(total=Count("id")).values_list(
            "risk_level", "total"
        )
    )
    total = sum(counts.values())
    return {
        "total": total,
        "levels": [
            {
                "value": value,
                "label": label,
                "count": counts.get(value, 0),
                "percent": round(counts.get(value, 0) / total * 100, 1) if total else 0,
            }
            for value, label in Prediction.RiskLevel.choices
        ],
    }
