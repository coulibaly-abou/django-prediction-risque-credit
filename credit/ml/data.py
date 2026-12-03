"""Téléchargement et validation du jeu de données German Credit."""

import logging
import urllib.request
from pathlib import Path

import pandas as pd

from credit.features import (
    CATEGORICAL_FEATURES,
    EXCLUDED_COLUMNS,
    FEATURE_COLUMNS,
    TARGET_COLUMN,
)

logger = logging.getLogger(__name__)

DATASET_FILENAME = "german_credit.csv"
MIN_ROWS = 100
DOWNLOAD_TIMEOUT_SECONDS = 60
MAX_DOWNLOAD_BYTES = 10 * 1024 * 1024  # 10 Mo : le vrai fichier fait ~200 Ko


class DatasetError(Exception):
    """Le jeu de données est introuvable, illisible ou ne respecte pas le schéma attendu."""


def download_dataset(url: str, destination_dir: Path) -> Path:
    """Télécharge le CSV depuis `url`, le valide, puis l'enregistre dans `destination_dir`."""
    if not url.startswith("https://"):
        raise DatasetError(f"Seules les URL https sont acceptées : {url}")
    logger.info("Téléchargement du jeu de données depuis %s", url)
    try:
        with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:  # noqa: S310
            raw = response.read(MAX_DOWNLOAD_BYTES + 1)
    except OSError as exc:
        raise DatasetError(f"Téléchargement impossible depuis {url} : {exc}") from exc
    if len(raw) > MAX_DOWNLOAD_BYTES:
        raise DatasetError("Fichier téléchargé trop volumineux (> 10 Mo).")

    destination_dir.mkdir(parents=True, exist_ok=True)
    temporary_path = destination_dir / f"{DATASET_FILENAME}.part"
    temporary_path.write_bytes(raw)
    try:
        validate_dataset(pd.read_csv(temporary_path))
    except (DatasetError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        temporary_path.unlink(missing_ok=True)
        raise DatasetError(f"Fichier téléchargé invalide : {exc}") from exc

    final_path = destination_dir / DATASET_FILENAME
    temporary_path.replace(final_path)
    logger.info("Jeu de données enregistré dans %s", final_path)
    return final_path


def load_dataset(path: Path) -> pd.DataFrame:
    """Lit et valide le CSV local."""
    if not path.exists():
        raise DatasetError(f"Fichier introuvable : {path}. Lancez `python manage.py fetch_data`.")
    try:
        frame = pd.read_csv(path)
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise DatasetError(f"CSV illisible : {exc}") from exc
    validate_dataset(frame)
    return frame


def validate_dataset(frame: pd.DataFrame) -> None:
    """Vérifie colonnes, taille, valeurs manquantes, cible et modalités."""
    expected = {*FEATURE_COLUMNS, TARGET_COLUMN, *EXCLUDED_COLUMNS}
    missing = sorted(expected - set(frame.columns))
    if missing:
        raise DatasetError(f"Colonnes manquantes : {', '.join(missing)}")
    if len(frame) < MIN_ROWS:
        raise DatasetError(f"Trop peu de lignes : {len(frame)} (minimum {MIN_ROWS}).")

    used = frame[[*FEATURE_COLUMNS, TARGET_COLUMN]]
    if used.isna().any().any():
        raise DatasetError("Le jeu de données contient des valeurs manquantes.")
    if not set(frame[TARGET_COLUMN].unique()) <= {0, 1}:
        raise DatasetError(f"La cible `{TARGET_COLUMN}` doit valoir 0 ou 1.")

    for feature in CATEGORICAL_FEATURES:
        unknown = set(frame[feature.name].unique()) - set(feature.values)
        if unknown:
            raise DatasetError(f"Modalités inconnues pour `{feature.name}` : {sorted(unknown)}")
