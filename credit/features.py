"""Description des variables du jeu de données German Credit.

Ce module est la source unique de vérité sur les variables : il sert à valider
le CSV téléchargé, à construire le pipeline de machine learning et à générer
le formulaire Django (libellés en français).

Les variables `personal_status_sex` (sexe / situation familiale) et
`foreign_worker` (nationalité) sont volontairement EXCLUES du modèle : ce sont
des critères discriminatoires qu'un modèle d'octroi de crédit ne doit pas utiliser.
"""

from dataclasses import dataclass

TARGET_COLUMN = "credit_risk"
# Dans le CSV : 1 = bon payeur, 0 = mauvais payeur. On prédit le DÉFAUT (0).
DEFAULT_LABEL = 0
EXCLUDED_COLUMNS = ("personal_status_sex", "foreign_worker")


@dataclass(frozen=True)
class NumericFeature:
    name: str
    label: str
    help_text: str
    min_value: int
    max_value: int
    initial: int


@dataclass(frozen=True)
class CategoricalFeature:
    name: str
    label: str
    help_text: str
    choices: tuple[tuple[str, str], ...]  # (valeur dans le CSV, libellé français)

    @property
    def values(self) -> tuple[str, ...]:
        return tuple(value for value, _ in self.choices)

    def label_for(self, value: str) -> str:
        return dict(self.choices).get(value, value)


NUMERIC_FEATURES: tuple[NumericFeature, ...] = (
    NumericFeature("duration", "Durée du crédit (mois)", "Entre 1 et 120 mois.", 1, 120, 24),
    NumericFeature("amount", "Montant demandé (DM)", "Montant en Deutsche Mark.", 100, 100_000, 3000),
    NumericFeature(
        "installment_rate",
        "Poids de la mensualité",
        "Part de la mensualité dans le revenu : 1 = faible … 4 = forte.",
        1, 4, 3,
    ),
    NumericFeature(
        "present_residence",
        "Ancienneté dans le logement",
        "1 = moins d'un an … 4 = plus de 7 ans.",
        1, 4, 2,
    ),
    NumericFeature("age", "Âge (années)", "Entre 18 et 100 ans.", 18, 100, 35),
    NumericFeature(
        "number_credits", "Crédits déjà en cours dans la banque", "Classe de 1 à 4.", 1, 4, 1
    ),
    NumericFeature(
        "people_liable", "Personnes à charge", "1 = 0 à 2 personnes, 2 = 3 ou plus.", 1, 2, 1
    ),
)

CATEGORICAL_FEATURES: tuple[CategoricalFeature, ...] = (
    CategoricalFeature("status", "Compte courant", "Solde du compte courant.", (
        ("no checking account", "Pas de compte courant"),
        ("... < 100 DM", "Solde inférieur à 100 DM"),
        ("0 <= ... < 200 DM", "Solde entre 0 et 200 DM"),
        ("... >= 200 DM / salary for at least 1 year", "200 DM ou plus / salaire versé depuis 1 an"),
    )),
    CategoricalFeature("credit_history", "Historique de crédit", "", (
        ("no credits taken/all credits paid back duly", "Aucun crédit / tous remboursés à temps"),
        ("all credits at this bank paid back duly", "Tous les crédits de cette banque remboursés"),
        ("existing credits paid back duly till now", "Crédits en cours remboursés à temps"),
        ("delay in paying off in the past", "Retards de paiement dans le passé"),
        ("critical account/other credits existing", "Compte critique / autres crédits ailleurs"),
    )),
    CategoricalFeature("purpose", "Objet du crédit", "", (
        ("car (new)", "Voiture neuve"),
        ("car (used)", "Voiture d'occasion"),
        ("furniture/equipment", "Meubles / équipement"),
        ("radio/television", "Radio / télévision"),
        ("domestic appliances", "Électroménager"),
        ("repairs", "Réparations"),
        ("education", "Études"),
        ("retraining", "Reconversion"),
        ("business", "Activité professionnelle"),
        ("others", "Autre"),
    )),
    CategoricalFeature("savings", "Épargne", "", (
        ("unknown/no savings account", "Inconnue / pas d'épargne"),
        ("... < 100 DM", "Moins de 100 DM"),
        ("100 <= ... < 500 DM", "De 100 à 500 DM"),
        ("500 <= ... < 1000 DM", "De 500 à 1000 DM"),
        ("... >= 1000 DM", "1000 DM ou plus"),
    )),
    CategoricalFeature("employment_duration", "Ancienneté dans l'emploi", "", (
        ("unemployed", "Sans emploi"),
        ("... < 1 year", "Moins d'un an"),
        ("1 <= ... < 4 years", "De 1 à 4 ans"),
        ("4 <= ... < 7 years", "De 4 à 7 ans"),
        ("... >= 7 years", "7 ans ou plus"),
    )),
    CategoricalFeature("other_debtors", "Autre débiteur / garant", "", (
        ("none", "Aucun"),
        ("co-applicant", "Co-emprunteur"),
        ("guarantor", "Garant"),
    )),
    CategoricalFeature("property", "Patrimoine", "Bien le plus important.", (
        ("real estate", "Bien immobilier"),
        ("building society savings agreement/life insurance", "Épargne logement / assurance vie"),
        ("car or other", "Voiture ou autre"),
        ("unknown/no property", "Inconnu / aucun bien"),
    )),
    CategoricalFeature("other_installment_plans", "Autres crédits en cours", "", (
        ("none", "Aucun"),
        ("bank", "Auprès d'une banque"),
        ("stores", "Auprès de magasins"),
    )),
    CategoricalFeature("housing", "Logement", "", (
        ("rent", "Locataire"),
        ("own", "Propriétaire"),
        ("for free", "Logé gratuitement"),
    )),
    CategoricalFeature("job", "Emploi", "", (
        ("unemployed/unskilled - non-resident", "Sans emploi / non qualifié non résident"),
        ("unskilled - resident", "Non qualifié résident"),
        ("skilled employee/official", "Employé qualifié / fonctionnaire"),
        ("management/self-employed/highly qualified employee/officer", "Cadre / indépendant / très qualifié"),
    )),
    CategoricalFeature("telephone", "Téléphone à son nom", "", (
        ("no", "Non"),
        ("yes", "Oui"),
    )),
)

NUMERIC_COLUMNS: tuple[str, ...] = tuple(f.name for f in NUMERIC_FEATURES)
CATEGORICAL_COLUMNS: tuple[str, ...] = tuple(f.name for f in CATEGORICAL_FEATURES)
FEATURE_COLUMNS: tuple[str, ...] = NUMERIC_COLUMNS + CATEGORICAL_COLUMNS
FEATURE_LABELS: dict[str, str] = {
    f.name: f.label for f in (*NUMERIC_FEATURES, *CATEGORICAL_FEATURES)
}
CATEGORICAL_BY_NAME: dict[str, CategoricalFeature] = {f.name: f for f in CATEGORICAL_FEATURES}
