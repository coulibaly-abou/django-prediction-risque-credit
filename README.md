# CrédiScore : prédiction du risque de crédit avec Django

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
pip install -r requirements.txt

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

Codes d'erreur : `400` (JSON invalide), `422` (données invalides, détail par champ), `503` (modèle non entraîné).

## Tests

```bash
pytest --cov=credit
```

44 tests (données, entraînement, prédiction, pages web, API, admin, commandes) avec une couverture de 99 %.
Les tests utilisent un jeu de données synthétique et n'ont pas besoin d'Internet.

## Structure

```
config/                 réglages et routes Django
credit/
├── features.py         description des variables (libellés FR, validation, exclusions)
├── ml/data.py          téléchargement + validation du CSV
├── ml/training.py      comparaison des modèles, évaluation, sauvegarde
├── ml/predictor.py     chargement du modèle et prédiction
├── services.py         logique partagée web / API
├── views.py, urls.py   pages et API
├── models.py, admin.py historique des prédictions
├── management/commands fetch_data, train_model
├── templates/, static/ interface
└── tests/              suite pytest
```

## Production

Variables d'environnement : `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` (obligatoire dans ce cas) et `DJANGO_ALLOWED_HOSTS`.

> Projet pédagogique : ce modèle, entraîné sur des données historiques allemandes des années 1970-1990,
> ne doit pas servir à de vraies décisions de crédit.
