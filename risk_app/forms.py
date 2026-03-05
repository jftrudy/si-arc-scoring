from django import forms
from .models import DemandePret, Particulier, Garant, CompteBancaire

# --- WIDGET PERSONNALISÉ POUR FICHIERS MULTIPLES ---
class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True

class ParticulierForm(forms.ModelForm):
    revenus_mensuels = forms.IntegerField(
        label="Revenus mensuels nets (FCFA)",
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '1', 'min': '0'})
    )

    class Meta:
        model = Particulier
        fields = ['nom', 'prenom', 'email', 'telephone', 'adresse', 'date_naissance', 
                  'statut_professionnel', 'revenus_mensuels', 'niveau_etude']
        widgets = {
            'date_naissance': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'statut_professionnel': forms.Select(attrs={'class': 'form-select'}),
            'adresse': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}), 
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields:
            if 'class' not in self.fields[field].widget.attrs:
                self.fields[field].widget.attrs.update({'class': 'form-control'})

class DemandePretForm(forms.ModelForm):
    client = forms.ModelChoiceField(
        queryset=Particulier.objects.all().order_by('-id'),
        label="Sélectionner le Client",
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_client_select'})
    )

    montant_demande = forms.IntegerField(
        label="Montant souhaité (FCFA)",
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '1', 'min': '0'})
    )
    
    mensualite_estimee = forms.IntegerField(
        label="Mensualité estimée (Calcul auto)",
        required=False,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '1'})
    )

    class Meta:
        model = DemandePret
        fields = ['client', 'montant_demande', 'duree_mois', 'mensualite_estimee']
        labels = {'duree_mois': 'Durée (Mois)'}
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields:
            if field != 'client':
                self.fields[field].widget.attrs.update({'class': 'form-control'})

class GarantForm(forms.ModelForm):
    revenus_mensuels = forms.IntegerField(
        label="Revenus mensuels du garant (FCFA)",
        required=False,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '1', 'min': '0'})
    )
    charges_existantes = forms.IntegerField(
        label="Charges existantes (FCFA)",
        required=False,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '1', 'min': '0'})
    )

    class Meta:
        model = Garant
        fields = ['nom_complet', 'revenus_mensuels', 'charges_existantes', 'relation_client']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields:
            self.fields[field].widget.attrs.update({'class': 'form-control'})

class DocumentForm(forms.Form):
    fichiers = forms.FileField(
        widget=MultipleFileInput(attrs={'class': 'form-control'}),
        label="Pièces Justificatives",
        required=False
    )

class CompteBancaireForm(forms.ModelForm):
    numero_compte = forms.CharField(
        label="Numéro de Compte",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: SN000123456789'})
    )
    solde = forms.DecimalField(
        label="Solde initial (FCFA)",
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '1', 'min': '0'})
    )
    # --- NOUVEAU : Champ pour initialiser l'historique bancaire ---
    incidents_historique = forms.IntegerField(
        label="Incidents de paiement (12 derniers mois)",
        required=False,
        initial=0,
        widget=forms.NumberInput(attrs={'class': 'form-control bg-red-50 text-red-700', 'step': '1', 'min': '0'})
    )

    class Meta:
        model = CompteBancaire
        fields = ['numero_compte', 'solde']