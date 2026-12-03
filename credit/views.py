"""Pages web et API JSON de l'application de risque de crédit."""

import json
import logging

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from credit.forms import CreditApplicationForm
from credit.ml.predictor import ModelNotTrainedError, load_metrics
from credit.models import Prediction
from credit.ratelimit import rate_limit
from credit.services import (
    create_prediction,
    dataset_overview,
    describe_inputs,
    predictions_overview,
)

logger = logging.getLogger(__name__)

HISTORY_PAGE_SIZE = 20
MAX_IMPORTANCES_SHOWN = 10
TOO_MANY_REQUESTS = 429


def _web_limited(request: HttpRequest, retry_after: int) -> HttpResponse:
    context = {"retry_after": retry_after}
    return render(request, "credit/429.html", context, status=TOO_MANY_REQUESTS)


def _api_limited(request: HttpRequest, retry_after: int) -> JsonResponse:
    message = f"Trop de requêtes. Réessayez dans {retry_after} secondes."
    return _api_response(None, message, TOO_MANY_REQUESTS)


@require_http_methods(["GET", "POST"])
@rate_limit("web_predict", _web_limited)
def home(request: HttpRequest) -> HttpResponse:
    form = CreditApplicationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            prediction = create_prediction(form.cleaned_data, source=Prediction.Source.WEB)
        except ModelNotTrainedError as exc:
            messages.error(request, str(exc))
        else:
            return redirect("credit:detail", pk=prediction.pk)
    return render(request, "credit/home.html", {"form": form, "metrics": load_metrics()})


@require_GET
def prediction_detail(request: HttpRequest, pk: int) -> HttpResponse:
    prediction = get_object_or_404(Prediction, pk=pk)
    context = {"prediction": prediction, "inputs": describe_inputs(prediction.inputs)}
    return render(request, "credit/detail.html", context)


@require_GET
def history(request: HttpRequest) -> HttpResponse:
    page = Paginator(Prediction.objects.all(), HISTORY_PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "credit/history.html", {"page": page})


@require_GET
def dashboard(request: HttpRequest) -> HttpResponse:
    metrics = load_metrics()
    importances = []
    if metrics:
        top = metrics["feature_importances"][:MAX_IMPORTANCES_SHOWN]
        highest = max((item["importance"] for item in top), default=0) or 1
        importances = [
            {**item, "width": max(round(item["importance"] / highest * 100), 0)} for item in top
        ]
    context = {
        "metrics": metrics,
        "importances": importances,
        "dataset": dataset_overview(),
        "predictions": predictions_overview(),
    }
    return render(request, "credit/dashboard.html", context)


def _api_response(data: dict | None, error: str | None, status: int) -> JsonResponse:
    payload = {"success": error is None, "data": data, "error": error}
    return JsonResponse(payload, status=status, json_dumps_params={"ensure_ascii": False})


@csrf_exempt  # API sans session ni cookie : la protection CSRF ne s'applique pas.
@require_POST
@rate_limit("api_predict", _api_limited)
def api_predict(request: HttpRequest) -> JsonResponse:
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _api_response(None, "Le corps de la requête doit être un JSON valide.", 400)
    if not isinstance(body, dict):
        return _api_response(None, "Le JSON doit être un objet {variable: valeur}.", 400)

    form = CreditApplicationForm(body)
    if not form.is_valid():
        errors = {field: [str(e) for e in errs] for field, errs in form.errors.items()}
        return _api_response({"errors": errors}, "Données invalides.", 422)
    try:
        prediction = create_prediction(form.cleaned_data, source=Prediction.Source.API)
    except ModelNotTrainedError as exc:
        logger.error("Prédiction API impossible : %s", exc)
        return _api_response(None, str(exc), 503)

    data = {
        "id": prediction.pk,
        "probability_default": prediction.probability,
        "risk_level": prediction.risk_level,
        "decision": prediction.decision,
        "model": prediction.model_name,
    }
    return _api_response(data, None, 201)


@require_GET
def api_model_info(request: HttpRequest) -> JsonResponse:
    metrics = load_metrics()
    if metrics is None:
        return _api_response(None, "Aucun modèle entraîné.", 503)
    data = {key: metrics[key] for key in ("model_name", "trained_at", "cv_roc_auc", "test")}
    return _api_response(data, None, 200)
