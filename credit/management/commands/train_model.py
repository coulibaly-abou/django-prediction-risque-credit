"""`python manage.py train_model` : entraîne et sauvegarde le meilleur modèle."""

from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from credit.ml.data import DATASET_FILENAME, DatasetError, load_dataset
from credit.ml.training import save_artifacts, train


class Command(BaseCommand):
    help = "Compare plusieurs modèles, garde le meilleur (ROC AUC) et l'enregistre."

    def handle(self, *args, **options) -> None:
        data_path = Path(settings.DATA_DIR) / DATASET_FILENAME
        if not data_path.exists():
            self.stdout.write("Jeu de données absent : téléchargement…")
            call_command("fetch_data", stdout=self.stdout)
        try:
            frame = load_dataset(data_path)
        except DatasetError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(f"Entraînement sur {len(frame)} demandes de crédit…")
        result = train(frame)
        model_path = save_artifacts(result, Path(settings.ARTIFACTS_DIR))

        metrics = result.metrics
        for name, score in metrics["cv_roc_auc"].items():
            self.stdout.write(f"  {name:<24} ROC AUC (validation croisée) = {score:.3f}")
        test = metrics["test"]
        self.stdout.write(self.style.SUCCESS(
            f"Meilleur modèle : {metrics['model_name']} | test ROC AUC = {test['roc_auc']:.3f}"
            f" | rappel des défauts = {test['recall']:.0%} -> {model_path}"
        ))
