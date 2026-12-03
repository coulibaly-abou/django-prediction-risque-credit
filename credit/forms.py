"""Formulaire de demande de crédit, généré à partir de `credit.features`."""

from django import forms

from credit.features import CATEGORICAL_FEATURES, NUMERIC_FEATURES


class CreditApplicationForm(forms.Form):
    """Un champ par variable du modèle ; la validation sert aussi pour l'API JSON."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for feature in NUMERIC_FEATURES:
            self.fields[feature.name] = forms.IntegerField(
                label=feature.label,
                help_text=feature.help_text,
                min_value=feature.min_value,
                max_value=feature.max_value,
                initial=feature.initial,
            )
        for feature in CATEGORICAL_FEATURES:
            self.fields[feature.name] = forms.ChoiceField(
                label=feature.label,
                help_text=feature.help_text,
                choices=feature.choices,
            )
