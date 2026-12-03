"""Tests des pages web, de l'API et de l'administration."""

import json

import pytest
from django.urls import reverse

from credit.models import Prediction

pytestmark = pytest.mark.django_db


def post_json(client, payload) -> object:
    body = payload if isinstance(payload, str) else json.dumps(payload)
    return client.post(reverse("credit:api_predict"), body, content_type="application/json")


def test_home_page_displays_form(client, trained_settings):
    response = client.get(reverse("credit:home"))
    assert response.status_code == 200
    assert "Calculer le risque" in response.content.decode()


def test_form_submission_creates_prediction_and_redirects(client, trained_settings, applicant):
    response = client.post(reverse("credit:home"), applicant)
    prediction = Prediction.objects.get()
    assert response.status_code == 302
    assert response["Location"] == reverse("credit:detail", args=[prediction.pk])
    assert prediction.source == Prediction.Source.WEB
    assert prediction.inputs["age"] == applicant["age"]


def test_invalid_form_shows_errors(client, trained_settings, applicant):
    response = client.post(reverse("credit:home"), {**applicant, "age": 12})
    assert response.status_code == 200
    assert Prediction.objects.count() == 0
    assert response.context["form"].errors["age"]


def test_form_without_model_shows_message(client, untrained_settings, applicant):
    response = client.post(reverse("credit:home"), applicant)
    assert response.status_code == 200
    assert "train_model" in response.content.decode()
    assert Prediction.objects.count() == 0


def test_detail_page_shows_french_labels(client, trained_settings, applicant):
    client.post(reverse("credit:home"), applicant)
    prediction = Prediction.objects.get()
    response = client.get(reverse("credit:detail", args=[prediction.pk]))
    content = response.content.decode()
    assert response.status_code == 200
    assert "Voiture neuve" in content or "Pas de compte courant" in content


def test_detail_unknown_prediction_returns_404(client, trained_settings):
    assert client.get(reverse("credit:detail", args=[999])).status_code == 404


def test_history_lists_predictions(client, trained_settings, applicant):
    client.post(reverse("credit:home"), applicant)
    response = client.get(reverse("credit:history"))
    assert response.status_code == 200
    assert len(response.context["page"].object_list) == 1


def test_history_empty(client, trained_settings):
    response = client.get(reverse("credit:history"))
    assert "Aucune prédiction" in response.content.decode()


def test_dashboard_with_model(client, trained_settings, applicant):
    client.post(reverse("credit:home"), applicant)
    response = client.get(reverse("credit:dashboard"))
    assert response.status_code == 200
    assert response.context["dataset"]["n_rows"] > 0
    assert response.context["predictions"]["total"] == 1
    assert response.context["importances"]


def test_dashboard_without_model(client, untrained_settings):
    response = client.get(reverse("credit:dashboard"))
    assert response.status_code == 200
    assert response.context["metrics"] is None
    assert response.context["dataset"] is None


def test_api_predict_success(client, trained_settings, applicant):
    response = post_json(client, applicant)
    body = response.json()
    assert response.status_code == 201
    assert body["success"] is True and body["error"] is None
    assert 0 <= body["data"]["probability_default"] <= 1
    assert Prediction.objects.get().source == Prediction.Source.API


def test_api_predict_validation_errors(client, trained_settings, applicant):
    response = post_json(client, {**applicant, "purpose": "vacances", "amount": -5})
    body = response.json()
    assert response.status_code == 422
    assert body["success"] is False
    assert {"purpose", "amount"} <= set(body["data"]["errors"])


@pytest.mark.parametrize("payload", ["pas du json", "[1, 2, 3]"])
def test_api_predict_bad_json(client, trained_settings, payload):
    response = post_json(client, payload)
    assert response.status_code == 400
    assert response.json()["success"] is False


def test_api_predict_without_model(client, untrained_settings, applicant):
    assert post_json(client, applicant).status_code == 503


def test_api_predict_rejects_get(client, trained_settings):
    assert client.get(reverse("credit:api_predict")).status_code == 405


def test_api_model_info(client, trained_settings):
    body = client.get(reverse("credit:api_model")).json()
    assert body["success"] is True
    assert "roc_auc" in body["data"]["test"]


def test_api_model_info_without_model(client, untrained_settings):
    assert client.get(reverse("credit:api_model")).status_code == 503


def test_admin_lists_predictions(admin_client, trained_settings, applicant):
    post_json(admin_client, applicant)
    response = admin_client.get(reverse("admin:credit_prediction_changelist"))
    assert response.status_code == 200
