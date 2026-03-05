from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator

# --- 1. CHOIX MULTIPLES (ENUMS) ---
class StatutProfessionnel(models.TextChoices):
    SALARIE = 'SALARIE', 'Salarié (CDI/CDD)'
    FONCTIONNAIRE = 'FONCTIONNAIRE', 'Fonctionnaire'
    INDEPENDANT = 'INDEPENDANT', 'Indépendant / Libéral'
    RETRAITE = 'RETRAITE', 'Retraité'
    ETUDIANT = 'ETUDIANT', 'Étudiant'
    SANS_EMPLOI = 'SANS_EMPLOI', 'Sans Emploi'
    ENTREPRISE = 'ENTREPRISE', 'Entreprise (Personne Morale)'

class NiveauEtude(models.TextChoices):
    LICENCE = 'LICENCE', 'Licence (L1-L3)'
    MASTER = 'MASTER', 'Master (M1-M2)'
    DOCTORAT = 'DOCTORAT', 'Doctorat'
    AUTRE = 'AUTRE', 'Autre / Non Applicable'

class StatutDemande(models.TextChoices):
    SOUMIS = 'SOUMIS', 'Soumis (En attente)'
    EN_ANALYSE = 'EN_ANALYSE', 'En cours d\'analyse'
    VALIDE = 'VALIDE', 'Validé - Accord de principe'
    REFUSE = 'REFUSE', 'Refusé'
    ALERTE_FRAUDE = 'ALERTE_FRAUDE', 'Alerte Fraude / Incohérence'

class TypeDocument(models.TextChoices):
    IDENTITE = 'IDENTITE', 'Pièce d\'identité'
    BULLETIN_SALAIRE = 'BULLETIN', 'Bulletin de paie'
    RELEVE_BANCAIRE = 'RELEVE', 'Relevé Bancaire'
    JUSTIF_DOMICILE = 'DOMICILE', 'Justificatif de Domicile'
    CARTE_ETUDIANT = 'ETUDIANT', 'Carte Étudiant'
    BILAN_COMPTABLE = 'BILAN', 'Bilan Comptable'
    AUTRE = 'AUTRE', 'Autre document'

# --- 2. GESTION DES CLIENTS (HÉRITAGE) ---
class Client(models.Model):
    telephone = models.CharField(max_length=20)
    adresse = models.TextField()
    email = models.EmailField(unique=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Client {self.id} - {self.email}"

class Particulier(Client):
    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100)
    date_naissance = models.DateField()
    # CORRECTION : max_digits=15 pour accepter les très gros montants en FCFA
    revenus_mensuels = models.DecimalField(max_digits=15, decimal_places=2)
    statut_professionnel = models.CharField(
        max_length=20, 
        choices=StatutProfessionnel.choices,
        default=StatutProfessionnel.SALARIE
    )
    niveau_etude = models.CharField(
        max_length=20,
        choices=NiveauEtude.choices,
        default=NiveauEtude.AUTRE
    )

    def __str__(self):
        return f"{self.nom} {self.prenom} ({self.statut_professionnel})"

class Entreprise(Client):
    raison_sociale = models.CharField(max_length=200)
    numero_registre = models.CharField(max_length=50, unique=True)
    chiffre_affaires = models.DecimalField(max_digits=15, decimal_places=2)
    secteur_activite = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.raison_sociale} (CA: {self.chiffre_affaires})"

# --- 3. GESTION BANCAIRE ---
class CompteBancaire(models.Model):
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="comptes")
    numero_compte = models.CharField(max_length=50, unique=True)
    # CORRECTION : max_digits=15
    solde = models.DecimalField(max_digits=15, decimal_places=2)
    date_ouverture = models.DateField()

    def __str__(self):
        return f"Cpt {self.numero_compte}"

class Incident(models.Model):
    compte = models.ForeignKey(CompteBancaire, on_delete=models.CASCADE, related_name="incidents")
    date_incident = models.DateField()
    # CORRECTION : max_digits=15
    montant = models.DecimalField(max_digits=15, decimal_places=2)
    type_incident = models.CharField(max_length=50)
    est_regularise = models.BooleanField(default=False)

# --- 4. GESTION DU PRÊT ---
class DemandePret(models.Model):
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="demandes")
    # CORRECTION : max_digits=15
    montant_demande = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(1000)])
    duree_mois = models.IntegerField(validators=[MinValueValidator(1)])
    # CORRECTION : max_digits=15
    mensualite_estimee = models.DecimalField(max_digits=15, decimal_places=2)
    status = models.CharField(
        max_length=20, 
        choices=StatutDemande.choices, 
        default=StatutDemande.SOUMIS
    )
    date_soumission = models.DateTimeField(auto_now_add=True)
    conseiller = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"Prêt {self.montant_demande} - {self.status}"

class Garant(models.Model):
    demande = models.OneToOneField(DemandePret, on_delete=models.CASCADE, related_name="garant")
    nom_complet = models.CharField(max_length=150)
    # CORRECTION : max_digits=15
    revenus_mensuels = models.DecimalField(max_digits=15, decimal_places=2)
    # CORRECTION : max_digits=15
    charges_existantes = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    relation_client = models.CharField(max_length=50)

class ScoreRisque(models.Model):
    demande = models.ForeignKey(DemandePret, on_delete=models.CASCADE, related_name="scores")
    score_global = models.IntegerField()
    
    # --- LES DEUX CHAMPS MANQUANTS SONT LÀ ---
    classe_risque = models.CharField(max_length=1, default='D')
    decision_automatique = models.CharField(max_length=20, default='EN_ATTENTE')
    
    anomalie_detectee = models.BooleanField(default=False)
    details_calcul = models.JSONField()
    date_calcul = models.DateTimeField(auto_now_add=True)

class PieceJustificative(models.Model):
    demande = models.ForeignKey(DemandePret, on_delete=models.CASCADE, related_name="pieces")
    type_document = models.CharField(max_length=20, choices=TypeDocument.choices)
    fichier = models.FileField(upload_to='documents_clients/%Y/%m/')
    est_valide = models.BooleanField(default=False)
    date_upload = models.DateTimeField(auto_now_add=True)

class AuditLog(models.Model):
    demande = models.ForeignKey(DemandePret, on_delete=models.CASCADE)
    auteur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=100)
    date_action = models.DateTimeField(auto_now_add=True)