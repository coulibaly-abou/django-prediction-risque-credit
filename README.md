# CrédiScore : prédiction du risque de crédit avec Django

[![Tests](https://github.com/coulibaly-abou/django-prediction-risque-credit/actions/workflows/tests.yml/badge.svg)](https://github.com/coulibaly-abou/django-prediction-risque-credit/actions/workflows/tests.yml)
[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/coulibaly-abou/django-prediction-risque-credit)

Application web complète de **data science** : elle télécharge un jeu de données public sur le web,
entraîne et compare plusieurs modèles de machine learning, puis permet de prédire la
**probabilité de défaut de paiement** d'un demandeur de crédit, depuis une interface web ou une API JSON.

## Fonctionnalités

| Page | Adresse | Rôle |
|---|---|---|
| Prédire | `/` | Formulaire du demandeur, avec résultat et niveau de risque |
| Historique | `/historique/` | Toutes les prédictions enregistrées en base (paginées) |
| Tableau de bord | `/tableau-de-bord/` | Performances du modèle, comparaison des modèles, matrice de confusion, variables importantes, statistiques du jeu de données |
| Admin | `/admin/` | Administration Django de l'historique |
| API | `POST /api/predict/` · `GET /api/model/` | Prédiction et informations sur le modèle au format JSON |

## Données

- **Jeu de données :** *German Credit* (Hofmann, 1994), 1 000 demandes de crédit, 20 variables et une cible (bon ou mauvais payeur).
  Source d'origine : [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data) (licence CC BY 4.0).
- **Téléchargement :** depuis une copie CSV publique sur GitHub (`CREDIT_DATA_URL` dans `config/settings.py`). Le fichier est
  **validé** avant usage : colonnes, taille, valeurs manquantes, cible 0/1 et modalités connues.
- **Éthique :** les variables `personal_status_sex` (sexe et situation familiale) et `foreign_worker` (nationalité)
  sont **exclues du modèle**, car ce sont des critères discriminatoires interdits pour l'octroi d'un crédit.

## Démarche de machine learning

1. Découpage train/test stratifié (80 % / 20 %).
2. Prétraitement : standardisation des variables numériques et encodage *one-hot* des variables catégorielles (`Pipeline` scikit-learn).
3. **Comparaison de 3 modèles** en validation croisée stratifiée à 5 plis (ROC AUC) : régression logistique, forêt aléatoire et gradient boosting.
4. Le meilleur modèle est ré-entraîné, puis évalué sur le jeu de test (ROC AUC, exactitude, précision, rappel, F1, matrice de confusion).
5. Importance des variables par **permutation**.

Résultats obtenus :

| Modèle | ROC AUC (validation croisée) |
|---|---|
| Régression logistique | 0,760 |
| **Forêt aléatoire (retenu)** | **0,791** |
| Gradient boosting | 0,774 |

Sur le jeu de test, le modèle retenu obtient un **ROC AUC de 0,800** et un **rappel des défauts de 70 %**.

Niveaux de risque affichés : **faible** (< 30 %, crédit accordé), **modéré** (30 à 50 %, dossier à étudier) et **élevé** (≥ 50 %, crédit refusé).

## Installation

```bash
git clone https://github.com/coulibaly-abou/django-prediction-risque-credit.git
cd django-prediction-risque-credit
python -m venv .venv
# Windows : .venv\Scripts\Activate.ps1    |    macOS/Linux : source .venv/bin/activate
pip install -r requirements-dev.txt

python manage.py migrate          # crée la base SQLite
python manage.py train_model      # télécharge les données puis entraîne le modèle
python manage.py createsuperuser  # (optionnel) compte pour /admin
python manage.py runserver
```

Ouvrez ensuite <http://127.0.0.1:8000>.

`python manage.py fetch_data` re-télécharge les données seules (option `--url` pour une autre source https).

## API

```bash
curl -X POST http://127.0.0.1:8000/api/predict/ \
  -H "Content-Type: application/json" \
  -d '{"duration": 24, "amount": 3000, "installment_rate": 3, "present_residence": 2, "age": 35,
       "number_credits": 1, "people_liable": 1, "status": "no checking account",
       "credit_history": "existing credits paid back duly till now", "purpose": "car (used)",
       "savings": "... < 100 DM", "employment_duration": "1 <= ... < 4 years", "other_debtors": "none",
       "property": "car or other", "other_installment_plans": "none", "housing": "own",
       "job": "skilled employee/official", "telephone": "yes"}'
```

Réponse (format commun `success` / `data` / `error`) :

```json
{"success": true, "data": {"id": 3, "probability_default": 0.21, "risk_level": "faible",
 "decision": "Crédit accordé", "model": "Forêt aléatoire"}, "error": null}
```

Codes d'erreur : `400` (JSON invalide), `422` (données invalides, détail par champ), `429` (trop de requêtes,
avec l'en-tête `Retry-After`) et `503` (modèle non entraîné).

## Sécurité

- **Limite de requêtes par adresse IP :** 20 prédictions par minute sur le formulaire et 30 par minute sur l'API
  (réglables avec `RATE_LIMIT_WEB_PER_MINUTE` et `RATE_LIMIT_API_PER_MINUTE`). Au-delà, l'application répond `429`.
- **En-têtes :** Content-Security-Policy (ressources du site uniquement), `X-Frame-Options: DENY`, HSTS, cookies sécurisés et redirection HTTPS en production.
- **Clé secrète :** jamais écrite dans le code. Elle est générée par l'hébergeur (`DJANGO_SECRET_KEY`).
- Validation de toutes les entrées (formulaire et API) et de toutes les données téléchargées.

## Mise en ligne (Render, gratuit)

1. **Base de données (recommandé) :** créez une base PostgreSQL gratuite sur [Neon](https://neon.tech) (connexion avec GitHub),
   puis ouvrez **Connect**, laissez **Connection pooling** activé (adresse en `-pooler`) et cliquez sur **Copy snippet**
   pour obtenir la *connection string* (`postgresql://…?sslmode=require&channel_binding=require`).
   Ne la commitez jamais : elle contient le mot de passe.
2. Cliquez sur le bouton **Deploy to Render** en haut de cette page, puis connectez-vous avec GitHub.
3. Renseignez `DATABASE_URL` avec l'adresse Neon. Facultatif : `DJANGO_SUPERUSER_USERNAME` et `DJANGO_SUPERUSER_PASSWORD`
   pour créer le compte `/admin`.
4. Cliquez sur **Apply**. Render construit l'image Docker, ce qui télécharge les données et entraîne le modèle (environ 5 minutes), puis
   publie le site à une adresse du type `https://crediscore-xxxx.onrender.com`. Les tables sont créées automatiquement au démarrage.

Ensuite, chaque `git push` sur `main` redéploie automatiquement le site.

**Vérifier :** faites une prédiction sur le site, connectez-vous à `/admin/`, puis ouvrez l'onglet **Tables** de Neon :
la prédiction doit y apparaître.

**Tester Neon en local (PowerShell) :**

```powershell
$env:DATABASE_URL = "postgresql://…"   # chaîne copiée depuis Neon
python manage.py migrate
python manage.py runserver
```

> Offre gratuite : le site se met en veille après 15 minutes sans visite (premier chargement d'environ 1 minute).
> Avec `DATABASE_URL`, l'historique est **conservé** dans PostgreSQL. Sans cette variable, SQLite est utilisé
> et l'historique est remis à zéro à chaque redémarrage.

### Avec Docker, sur n'importe quel hébergeur

```bash
docker build -t crediscore .
docker run -p 8000:8000 -e DJANGO_SECRET_KEY="une-longue-cle-aleatoire" \
  -e DJANGO_ALLOWED_HOSTS=localhost -e DJANGO_SSL_REDIRECT=0 crediscore
```

## Tests

```bash
pytest --cov=credit
```

53 tests (données, entraînement, prédiction, pages web, API, limite de requêtes, en-têtes de sécurité, admin, commandes)
avec une couverture de 99 %. Les tests utilisent un jeu de données synthétique et n'ont pas besoin d'Internet.
GitHub Actions les relance à chaque `push`, et vérifie aussi que l'image Docker se construit.

## Structure

```
config/                 réglages et routes Django
credit/
├── features.py         description des variables (libellés FR, validation, exclusions)
├── ml/data.py          téléchargement + validation du CSV
├── ml/training.py      comparaison des modèles, évaluation, sauvegarde
├── ml/predictor.py     chargement du modèle et prédiction
├── services.py         logique partagée web / API
├── ratelimit.py        limite de requêtes par adresse IP
├── views.py, urls.py   pages et API
├── models.py, admin.py historique des prédictions
├── management/commands fetch_data, train_model
├── templates/, static/ interface
└── tests/              suite pytest
Dockerfile, scripts/start.sh   image de production (gunicorn + WhiteNoise)
render.yaml                    déploiement Render
.github/workflows/tests.yml    intégration continue
```

## Variables d'environnement (production)

| Variable | Rôle |
|---|---|
| `DJANGO_DEBUG` | `0` en production |
| `DJANGO_SECRET_KEY` | obligatoire quand `DJANGO_DEBUG=0` |
| `DJANGO_ALLOWED_HOSTS` | noms de domaine autorisés (le domaine Render est ajouté automatiquement) |
| `DATABASE_URL` | base PostgreSQL (`postgresql://…`) ; SQLite si absente |
| `RATE_LIMIT_WEB_PER_MINUTE` / `RATE_LIMIT_API_PER_MINUTE` | limites de requêtes |
| `RATE_LIMIT_TRUSTED_PROXIES` | nombre de proxys devant l'application (`1` sur Render) |
| `DJANGO_SUPERUSER_USERNAME` / `DJANGO_SUPERUSER_PASSWORD` | création automatique du compte admin |

> Projet pédagogique : ce modèle, entraîné sur des données historiques allemandes des années 1970-1990,
> ne doit pas servir à de vraies décisions de crédit.
