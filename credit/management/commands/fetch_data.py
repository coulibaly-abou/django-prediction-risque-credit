"""`python manage.py fetch_data` : télécharge le jeu de données depuis le web."""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from credit.ml.data import DatasetError, download_dataset, load_dataset


class Command(BaseCommand):
    help = "Télécharge et valide le jeu de données German Credit."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--url", default=settings.CREDIT_DATA_URL, help="URL https du CSV.")

    def handle(self, *args, **options) -> None:
        try:
            path = download_dataset(options["url"], Path(settings.DATA_DIR))
            frame = load_dataset(path)
        except DatasetError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(
            f"Jeu de données téléchargé : {len(frame)} lignes, {frame.shape[1]} colonnes -> {path}"
        ))
