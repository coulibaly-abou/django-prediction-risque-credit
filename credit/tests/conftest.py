"""Fixtures partagées : jeu de données synthétique et modèle entraîné en dossier temporaire."""

import numpy as np
import pandas as pd
import pytest
from django.core.cache import cache

from credit.features import (
    CATEGORICAL_FEATURES,
    EXCLUDED_COLUMNS,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
)
from credit.ml.data import DATASET_FILENAME
from credit.ml.training import save_artifacts, train

N_ROWS = 200


def make_dataset(n_rows: int = N_ROWS, seed: int = 0) -> pd.DataFrame:
    """Jeu de données réaliste (mêmes colonnes et modalités que le vrai CSV)."""
    rng = np.random.default_rng(seed)
    columns = {}
    for feature in NUMERIC_FEATURES:
        columns[feature.name] = rng.integers(feature.min_value, feature.max_value + 1, n_rows)
    for feature in CATEGORICAL_FEATURES:
        columns[feature.name] = rng.choice(feature.values, n_rows)
    for name in EXCLUDED_COLUMNS:
        columns[name] = rng.choice(["a", "b"], n_rows)
    frame = pd.DataFrame(columns)
    # Signal simple : les crédits longs et les retards passés font défaut plus souvent.
    risk = (frame["duration"] > 60) | (frame["credit_history"] == "delay in paying off in the past")
    frame[TARGET_COLUMN] = np.where(risk, 0, 1)
    frame.loc[frame.sample(frac=0.1, random_state=seed).index, TARGET_COLUMN] ^= 1
    return frame


@pytest.fixture(autouse=True)
def clear_rate_limit_cache():
    """Chaque test démarre avec des compteurs de requêtes à zéro."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def dataset() -> pd.DataFrame:
    return make_dataset()


@pytest.fixture
def applicant() -> dict:
    """Un demandeur valide, au format du formulaire et de l'API."""
    values = {feature.name: feature.initial for feature in NUMERIC_FEATURES}
    values.update({feature.name: feature.values[0] for feature in CATEGORICAL_FEATURES})
    return values


@pytest.fixture(scope="session")
def trained_artifacts(tmp_path_factory) -> dict:
    """Entraîne une seule fois un modèle sur le jeu synthétique (partagé par les tests)."""
    root = tmp_path_factory.mktemp("ml")
    frame = make_dataset()
    data_dir, artifacts_dir = root / "data", root / "artifacts"
    data_dir.mkdir()
    frame.to_csv(data_dir / DATASET_FILENAME, index=False)
    result = train(frame)
    save_artifacts(result, artifacts_dir)
    return {"data_dir": data_dir, "artifacts_dir": artifacts_dir, "metrics": result.metrics}


@pytest.fixture
def trained_settings(settings, trained_artifacts):
    settings.DATA_DIR = trained_artifacts["data_dir"]
    settings.ARTIFACTS_DIR = trained_artifacts["artifacts_dir"]
    return settings


@pytest.fixture
def untrained_settings(settings, tmp_path):
    settings.DATA_DIR = tmp_path / "data"
    settings.ARTIFACTS_DIR = tmp_path / "artifacts"
    return settings
