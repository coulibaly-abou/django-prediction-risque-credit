"""Tests de la limitation du nombre de requêtes et des en-têtes de sécurité."""

import json

import pytest
from django.test import RequestFactory
from django.urls import reverse

from credit.models import Prediction
from credit.ratelimit import client_ip, is_rate_limited

pytestmark = pytest.mark.django_db


@pytest.fixture
def low_limits(settings):
    settings.RATE_LIMITS = {"web_predict": (2, 60), "api_predict": (2, 60)}
    return settings


def test_client_ip_uses_remote_addr_without_proxy(settings):
    settings.RATE_LIMIT_TRUSTED_PROXIES = 0
    request = RequestFactory().get("/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="1.2.3.4")
    assert client_ip(request) == "10.0.0.1"


def test_client_ip_reads_rightmost_forwarded_hop_behind_proxy(settings):
    settings.RATE_LIMIT_TRUSTED_PROXIES = 1
    # "6.6.6.6" a été inventé par le client : il ne doit pas être utilisé.
    request = RequestFactory().get("/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6, 1.2.3.4")
    assert client_ip(request) == "1.2.3.4"


def test_client_ip_falls_back_when_header_missing(settings):
    settings.RATE_LIMIT_TRUSTED_PROXIES = 1
    request = RequestFactory().get("/", REMOTE_ADDR="10.0.0.1")
    assert client_ip(request) == "10.0.0.1"


def test_counter_blocks_after_limit(low_limits):
    request = RequestFactory().post("/", REMOTE_ADDR="10.0.0.2")
    results = [is_rate_limited(request, "web_predict") for _ in range(3)]
    assert [limited for limited, _ in results] == [False, False, True]
    assert all(1 <= retry_after <= 60 for _, retry_after in results)


def test_limits_are_per_ip(low_limits):
    first = RequestFactory().post("/", REMOTE_ADDR="10.0.0.3")
    other = RequestFactory().post("/", REMOTE_ADDR="10.0.0.4")
    for _ in range(3):
        is_rate_limited(first, "web_predict")
    assert is_rate_limited(other, "web_predict")[0] is False


def test_web_form_returns_429_page(client, trained_settings, low_limits, applicant):
    for _ in range(2):
        assert client.post(reverse("credit:home"), applicant).status_code == 302
    response = client.post(reverse("credit:home"), applicant)
    assert response.status_code == 429
    assert "Retry-After" in response
    assert "Trop de demandes" in response.content.decode()
    assert Prediction.objects.count() == 2


def test_get_requests_are_not_limited(client, trained_settings, low_limits):
    for _ in range(5):
        assert client.get(reverse("credit:home")).status_code == 200


def test_api_returns_429_json(client, trained_settings, low_limits, applicant):
    url = reverse("credit:api_predict")
    for _ in range(2):
        client.post(url, json.dumps(applicant), content_type="application/json")
    response = client.post(url, json.dumps(applicant), content_type="application/json")
    body = response.json()
    assert response.status_code == 429
    assert body["success"] is False and "Trop de requêtes" in body["error"]
    assert int(response["Retry-After"]) >= 1


def test_security_headers_are_sent(client, trained_settings):
    response = client.get(reverse("credit:home"))
    csp = response["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert response["X-Frame-Options"] == "DENY"
    assert response["Referrer-Policy"] == "strict-origin-when-cross-origin"
