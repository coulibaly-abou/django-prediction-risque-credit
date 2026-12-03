"""Tests du téléchargement et de la validation du jeu de données."""

import io
from unittest import mock

import pytest

from credit.features import TARGET_COLUMN
from credit.ml.data import DATASET_FILENAME, DatasetError, download_dataset, load_dataset, validate_dataset

from .conftest import make_dataset


def test_valid_dataset_passes_validation(dataset):
    validate_dataset(dataset)


def test_missing_column_is_rejected(dataset):
    with pytest.raises(DatasetError, match="Colonnes manquantes"):
        validate_dataset(dataset.drop(columns=["age"]))


def test_too_few_rows_is_rejected(dataset):
    with pytest.raises(DatasetError, match="Trop peu de lignes"):
        validate_dataset(dataset.head(10))


def test_missing_values_are_rejected(dataset):
    dataset.loc[0, "age"] = None
    with pytest.raises(DatasetError, match="valeurs manquantes"):
        validate_dataset(dataset)


def test_invalid_target_is_rejected(dataset):
    dataset.loc[0, TARGET_COLUMN] = 2
    with pytest.raises(DatasetError, match="0 ou 1"):
        validate_dataset(dataset)


def test_unknown_category_is_rejected(dataset):
    dataset.loc[0, "purpose"] = "vacances"
    with pytest.raises(DatasetError, match="Modalités inconnues"):
        validate_dataset(dataset)


def test_load_dataset_missing_file(tmp_path):
    with pytest.raises(DatasetError, match="introuvable"):
        load_dataset(tmp_path / "absent.csv")


def _fake_response(content: bytes) -> mock.MagicMock:
    response = mock.MagicMock()
    response.__enter__.return_value = io.BytesIO(content)
    return response


def test_download_dataset_saves_valid_csv(tmp_path):
    csv_bytes = make_dataset().to_csv(index=False).encode()
    with mock.patch("urllib.request.urlopen", return_value=_fake_response(csv_bytes)):
        path = download_dataset("https://exemple.org/data.csv", tmp_path)
    assert path == tmp_path / DATASET_FILENAME
    assert len(load_dataset(path)) == len(make_dataset())


def test_download_dataset_rejects_invalid_csv(tmp_path):
    with mock.patch("urllib.request.urlopen", return_value=_fake_response(b"a,b\n1,2\n")):
        with pytest.raises(DatasetError, match="invalide"):
            download_dataset("https://exemple.org/data.csv", tmp_path)
    assert not any(tmp_path.iterdir())


def test_download_dataset_requires_https(tmp_path):
    with pytest.raises(DatasetError, match="https"):
        download_dataset("http://exemple.org/data.csv", tmp_path)


def test_download_dataset_network_error(tmp_path):
    with mock.patch("urllib.request.urlopen", side_effect=OSError("réseau coupé")):
        with pytest.raises(DatasetError, match="Téléchargement impossible"):
            download_dataset("https://exemple.org/data.csv", tmp_path)
