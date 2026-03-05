from django.contrib import admin
from .models import (
    Particulier, Entreprise, CompteBancaire, Incident,
    DemandePret, Garant, PieceJustificative, ScoreRisque, AuditLog
)

# --- CLIENTS ---
@admin.register(Particulier)
class ParticulierAdmin(admin.ModelAdmin):
    list_display = ('nom', 'prenom', 'email', 'statut_professionnel', 'revenus_mensuels')
    search_fields = ('nom', 'email', 'telephone')

@admin.register(Entreprise)
class EntrepriseAdmin(admin.ModelAdmin):
    list_display = ('raison_sociale', 'numero_registre', 'email', 'chiffre_affaires')

# --- BANQUE ---
class IncidentInline(admin.TabularInline):
    model = Incident
    extra = 0 # On n'affiche pas de ligne vide par défaut

@admin.register(CompteBancaire)
class CompteBancaireAdmin(admin.ModelAdmin):
    list_display = ('numero_compte', 'client', 'solde', 'date_ouverture')
    inlines = [IncidentInline] # Permet de voir les incidents directement dans le compte

# --- PRÊTS ---
class PieceJustificativeInline(admin.TabularInline):
    model = PieceJustificative
    extra = 0

class ScoreRisqueInline(admin.StackedInline):
    model = ScoreRisque
    extra = 0
    readonly_fields = ('score_global', 'details_calcul', 'date_calcul')

@admin.register(DemandePret)
class DemandePretAdmin(admin.ModelAdmin):
    list_display = ('id', 'client', 'montant_demande', 'status', 'date_soumission', 'conseiller')
    list_filter = ('status', 'date_soumission') # Ajoute un filtre latéral
    search_fields = ('client__email',)
    
    # C'est ici la magie : on voit tout le dossier sur une seule page
    inlines = [PieceJustificativeInline, ScoreRisqueInline]

# --- BONUS ---
@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('date_action', 'auteur', 'action', 'demande')
    readonly_fields = ('date_action', 'auteur', 'action', 'demande') # On ne doit pas pouvoir falsifier les logs