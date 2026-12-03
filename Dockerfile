# Image de production de CrédiScore.
# Les données sont téléchargées et le modèle est entraîné PENDANT la construction :
# le conteneur démarre donc avec un modèle prêt à l'emploi.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Clé temporaire, utilisée uniquement pendant la construction (jamais au démarrage).
RUN DJANGO_SECRET_KEY=build-only-key python manage.py train_model \
 && DJANGO_DEBUG=0 DJANGO_SECRET_KEY=build-only-key python manage.py collectstatic --noinput

RUN useradd --create-home --uid 1000 appuser && chown -R appuser /app
USER appuser

ENV DJANGO_DEBUG=0 \
    PORT=8000 \
    RATE_LIMIT_TRUSTED_PROXIES=1

EXPOSE 8000
CMD ["sh", "scripts/start.sh"]
