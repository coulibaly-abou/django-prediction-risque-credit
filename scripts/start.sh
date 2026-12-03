#!/bin/sh
# Démarrage du conteneur : base de données, compte admin (optionnel), serveur web.
set -e

python manage.py migrate --noinput

# Compte administrateur créé seulement si les deux variables sont définies.
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
    DJANGO_SUPERUSER_EMAIL="${DJANGO_SUPERUSER_EMAIL:-admin@example.com}" \
        python manage.py createsuperuser --noinput 2>/dev/null \
        || echo "Compte admin déjà existant : création ignorée."
fi

# 1 processus + 4 threads : le modèle n'est chargé qu'une fois en mémoire
# et la limite de requêtes (cache mémoire) est partagée.
exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers 1 \
    --threads 4 \
    --timeout 60 \
    --access-logfile -
