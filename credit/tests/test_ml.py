"""Tests de l'entraînement et de la prédiction."""

import pytest

from credit.features import EXCLUDED_COLUMNS, FEATURE_COLUMNS
from credit.ml.predictor import (
    ModelNotTrainedError,
    load_metrics,
    predict,
    risk_level_for,
)
from credit.ml.training import split_features_target


def test_excluded_columns_are_never_used_as_features(dataset):
    features, target = split_features_target(dataset)
    assert not set(EXCLUDED_COLUMNS) & set(features.columns)
    assert list(features.columns) == list(FEATURE_COLUMNS)
    assert set(target.unique()) <= {0, 1}


def test_training_produces_complete_metrics(trained_artifacts):
    metrics = trained_artifacts["metrics"]
    assert metrics["model_name"] in metrics["cv_roc_auc"]
    assert len(metrics["cv_roc_auc"]) == 3
    assert 0.5 < metrics["test"]["roc_auc"] <= 1.0  # le modèle apprend le signal synthétique
    assert len(metrics["feature_importances"]) == len(FEATURE_COLUMNS)
    assert sum(map(sum, metrics["test"]["confusion_matrix"])) == metrics["n_test"]


@pytest.mark.parametrize(
    ("probability", "expected"),
    [(0.0, "faible"), (0.29, "faible"), (0.30, "modere"), (0.49, "modere"), (0.50, "eleve"), (1.0, "eleve")],
)
def test_risk_levels(probability, expected):
    assert risk_level_for(probability) == expected


def test_predict_returns_probability(trained_settings, applicant):
    result = predict(applicant)
    assert 0.0 <= result.probability <= 1.0
    assert result.risk_level in {"faible", "modere", "eleve"}
    assert result.decision


def test_predict_detects_risky_profile(trained_settings, applicant):
    safe = predict({**applicant, "duration": 6, "credit_history": "all credits at this bank paid back duly"})
    risky = predict({**applicant, "duration": 110, "credit_history": "delay in paying off in the past"})
    assert risky.probability > safe.probability


def test_predict_rejects_missing_variables(trained_settings, applicant):
    del applicant["age"]
    with pytest.raises(ValueError, match="age"):
        predict(applicant)


def test_predict_without_model_raises(untrained_settings, applicant):
    with pytest.raises(ModelNotTrainedError):
        predict(applicant)
    assert load_metrics() is None
