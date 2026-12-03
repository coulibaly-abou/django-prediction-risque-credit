"""Routes de l'application credit."""

from django.urls import path

from credit import views

app_name = "credit"

urlpatterns = [
    path("", views.home, name="home"),
    path("prediction/<int:pk>/", views.prediction_detail, name="detail"),
    path("historique/", views.history, name="history"),
    path("tableau-de-bord/", views.dashboard, name="dashboard"),
    path("api/predict/", views.api_predict, name="api_predict"),
    path("api/model/", views.api_model_info, name="api_model"),
]
