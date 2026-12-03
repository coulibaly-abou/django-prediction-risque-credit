"""Tests des commandes `fetch_data` et `train_model`."""

from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from credit.ml.data import DATASET_FILENAME, DatasetError
from credit.ml.training import METRICS_FILENAME, MODEL_FILENAME

from .conftest import make_dataset


def fake_download(url, destination_dir):
    destination_dir.mkdir(parents=True, exist_ok=True)
    path = destination_dir / DATASET_FILENAME
    make_dataset().to_csv(path, index=False)
    return path


def test_train_model_downloads_then_trains(untrained_settings):
    output = StringIO()
    with mock.patch("credit.management.commands.fetch_data.download_dataset", side_effect=fake_download):
        call_command("train_model", stdout=output)
    assert (untrained_settings.ARTIFACTS_DIR / MODEL_FILENAME).exists()
    assert (untrained_settings.ARTIFACTS_DIR / METRICS_FILENAME).exists()
    assert "Meilleur modèle" in output.getvalue()


def test_fetch_data_reports_errors(untrained_settings):
    with mock.patch(
        "credit.management.commands.fetch_data.download_dataset",
        side_effect=DatasetError("serveur indisponible"),
    ):
        with pytest.raises(CommandError, match="serveur indisponible"):
            call_command("fetch_data", stdout=StringIO())
