"""Entraînement, comparaison et sauvegarde des modèles de risque de crédit."""

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import ClassifierMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from credit.features import (
    CATEGORICAL_COLUMNS,
    DEFAULT_LABEL,
    FEATURE_COLUMNS,
    FEATURE_LABELS,
    NUMERIC_COLUMNS,
    TARGET_COLUMN,
)

logger = logging.getLogger(__name__)

MODEL_FILENAME = "model.joblib"
METRICS_FILENAME = "metrics.json"
RANDOM_STATE = 42
TEST_SIZE = 0.2
CV_FOLDS = 5
DECISION_THRESHOLD = 0.5


@dataclass(frozen=True)
class TrainingResult:
    pipeline: Pipeline
    metrics: dict


def candidate_models() -> dict[str, ClassifierMixin]:
    """Modèles comparés par validation croisée."""
    return {
        "Régression logistique": LogisticRegression(
            max_iter=2000, class_weight="balanced", random_state=RANDOM_STATE
        ),
        "Forêt aléatoire": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, class_weight="balanced",
            random_state=RANDOM_STATE, n_jobs=-1,
        ),
        "Gradient boosting": GradientBoostingClassifier(random_state=RANDOM_STATE),
    }


def build_pipeline(model: ClassifierMixin) -> Pipeline:
    """Prétraitement (standardisation + one-hot) suivi du classifieur."""
    preprocessing = ColumnTransformer([
        ("numeriques", StandardScaler(), list(NUMERIC_COLUMNS)),
        ("categorielles", OneHotEncoder(handle_unknown="ignore"), list(CATEGORICAL_COLUMNS)),
    ])
    return Pipeline([("preprocessing", preprocessing), ("model", model)])


def split_features_target(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """X = variables autorisées, y = 1 si défaut de paiement."""
    features = frame[list(FEATURE_COLUMNS)].copy()
    target = (frame[TARGET_COLUMN] == DEFAULT_LABEL).astype(int)
    return features, target


def compare_models(x_train: pd.DataFrame, y_train: pd.Series) -> dict[str, float]:
    """ROC AUC moyenne en validation croisée stratifiée pour chaque modèle candidat."""
    folds = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    scores = {}
    for name, model in candidate_models().items():
        cv_scores = cross_val_score(
            build_pipeline(model), x_train, y_train, cv=folds, scoring="roc_auc"
        )
        scores[name] = round(float(np.mean(cv_scores)), 4)
        logger.info("%s : ROC AUC CV = %.4f", name, scores[name])
    return scores


def evaluate(pipeline: Pipeline, x_test: pd.DataFrame, y_test: pd.Series) -> dict:
    """Métriques sur le jeu de test jamais vu pendant l'entraînement."""
    probabilities = pipeline.predict_proba(x_test)[:, 1]
    predictions = (probabilities >= DECISION_THRESHOLD).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y_test, probabilities)), 4),
        "accuracy": round(float(accuracy_score(y_test, predictions)), 4),
        "precision": round(float(precision_score(y_test, predictions, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, predictions, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, predictions, zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_test, predictions, labels=[0, 1]).tolist(),
    }


def feature_importances(pipeline: Pipeline, x_test: pd.DataFrame, y_test: pd.Series) -> list[dict]:
    """Importance par permutation, calculée sur les variables d'origine."""
    result = permutation_importance(
        pipeline, x_test, y_test, scoring="roc_auc", n_repeats=10, random_state=RANDOM_STATE
    )
    ranked = sorted(
        zip(x_test.columns, result.importances_mean), key=lambda item: item[1], reverse=True
    )
    return [
        {"feature": name, "label": FEATURE_LABELS[name], "importance": round(float(value), 4)}
        for name, value in ranked
    ]


def train(frame: pd.DataFrame) -> TrainingResult:
    """Compare les modèles, ré-entraîne le meilleur et l'évalue sur le jeu de test."""
    features, target = split_features_target(frame)
    x_train, x_test, y_train, y_test = train_test_split(
        features, target, test_size=TEST_SIZE, stratify=target, random_state=RANDOM_STATE
    )
    cv_scores = compare_models(x_train, y_train)
    best_name = max(cv_scores, key=cv_scores.get)
    pipeline = build_pipeline(candidate_models()[best_name]).fit(x_train, y_train)

    metrics = {
        "model_name": best_name,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "n_rows": int(len(frame)),
        "n_train": int(len(x_train)),
        "n_test": int(len(x_test)),
        "default_rate": round(float(target.mean()), 4),
        "decision_threshold": DECISION_THRESHOLD,
        "cv_roc_auc": cv_scores,
        "test": evaluate(pipeline, x_test, y_test),
        "feature_importances": feature_importances(pipeline, x_test, y_test),
    }
    return TrainingResult(pipeline=pipeline, metrics=metrics)


def save_artifacts(result: TrainingResult, artifacts_dir: Path) -> Path:
    """Enregistre le pipeline (joblib) et les métriques (JSON)."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    model_path = artifacts_dir / MODEL_FILENAME
    joblib.dump(result.pipeline, model_path)
    (artifacts_dir / METRICS_FILENAME).write_text(
        json.dumps(result.metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return model_path
