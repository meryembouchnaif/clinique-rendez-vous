import re

from django import forms

from .models import RendezVous

TEL_MAROC = re.compile(r'^(?:\+212|0)[5-7]\d{8}$')


class ReservationForm(forms.ModelForm):
    class Meta:
        model = RendezVous
        fields = ['nom', 'prenom', 'age', 'telephone', 'email', 'motif']
        labels = {
            'nom': 'Nom', 'prenom': 'Prénom', 'age': 'Âge',
            'telephone': 'Téléphone', 'email': 'E-mail',
            'motif': 'Motif de consultation (facultatif)',
        }
        widgets = {
            'nom': forms.TextInput(attrs={'autocomplete': 'family-name'}),
            'prenom': forms.TextInput(attrs={'autocomplete': 'given-name'}),
            'age': forms.NumberInput(attrs={'min': 0, 'max': 120, 'inputmode': 'numeric'}),
            'telephone': forms.TextInput(attrs={
                'type': 'tel', 'autocomplete': 'tel', 'placeholder': '06 12 34 56 78'}),
            'email': forms.EmailInput(attrs={
                'autocomplete': 'email', 'placeholder': 'nom@exemple.com'}),
            'motif': forms.Textarea(attrs={'rows': 3}),
        }
        error_messages = {
            f: {'required': 'Ce champ est obligatoire.'}
            for f in ['nom', 'prenom', 'age', 'telephone', 'email']
        }

    def clean_nom(self):
        return self.cleaned_data['nom'].strip().upper()

    def clean_prenom(self):
        return self.cleaned_data['prenom'].strip().title()

    def clean_age(self):
        age = self.cleaned_data['age']
        if age is None or not 0 <= age <= 120:
            raise forms.ValidationError('Veuillez saisir un âge valide.')
        return age

    def clean_telephone(self):
        tel = re.sub(r'[\s.\-]', '', self.cleaned_data['telephone'])
        if not TEL_MAROC.match(tel):
            raise forms.ValidationError(
                'Numéro invalide (exemple : 06 12 34 56 78 ou +212 6 12 34 56 78).')
        return tel
