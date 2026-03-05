import threading
import time
from datetime import date
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.db.models import Count, Sum
from django.utils import timezone

# --- IMPORTS POUR LE PDF ---
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.pdfencrypt import StandardEncryption

# --- IMPORTS LOCAUX ---
from .models import DemandePret, ScoreRisque, AuditLog, PieceJustificative, TypeDocument
from .forms import ParticulierForm, DemandePretForm, GarantForm, DocumentForm
from .logic.scoring_engine import MoteurScoring

# ==========================================
# 1. TABLEAU DE BORD (DASHBOARD)
# ==========================================
@login_required
def dashboard(request):
    user = request.user
    est_manager = user.groups.filter(name='Manager').exists()
    data_stats = {}
    kpis = {}

    if est_manager:
        dossiers = DemandePret.objects.all().order_by('-date_soumission')
        
        stats_brutes = DemandePret.objects.values('status').annotate(total=Count('status'))
        data_stats = {item['status']: item['total'] for item in stats_brutes}
        
        total_dossiers = dossiers.count()
        montant_accorde = dossiers.filter(status='VALIDE').aggregate(Sum('montant_demande'))['montant_demande__sum'] or 0
        
        taux_approbation = 0
        if total_dossiers > 0:
            taux_approbation = round((data_stats.get('VALIDE', 0) / total_dossiers) * 100, 1)

        kpis = {
            'total_dossiers': total_dossiers,
            'montant_accorde': montant_accorde,
            'taux_approbation': taux_approbation,
            'alertes': data_stats.get('ALERTE_FRAUDE', 0)
        }
    else:
        dossiers = DemandePret.objects.filter(conseiller=user).order_by('-date_soumission')
        stats_brutes = dossiers.values('status').annotate(total=Count('status'))
        data_stats = {item['status']: item['total'] for item in stats_brutes}

    a_des_analyses_en_cours = dossiers.filter(status='EN_ANALYSE').exists()

    return render(request, 'risk_app/dashboard.html', {
        'dossiers': dossiers, 
        'est_manager': est_manager,
        'stats': data_stats,
        'kpis': kpis,
        'en_cours': a_des_analyses_en_cours
    })

# ==========================================
# 2. PRÉPARATION DES DONNÉES (POUR LE NOUVEAU MOTEUR)
# ==========================================
def construire_dossier_dict(demande):
    """
    Prépare le dictionnaire de données pour le NOUVEAU Moteur de Scoring.
    Il intègre maintenant l'âge, les revenus, les charges, etc.
    """
    age = 30
    statut = "SANS_EMPLOI"
    revenus = 0
    
    if hasattr(demande.client, 'particulier'):
        client_infos = demande.client.particulier
        statut = client_infos.statut_professionnel
        revenus = client_infos.revenus_mensuels
        
        # Calcul de l'âge
        today = date.today()
        age = today.year - client_infos.date_naissance.year - ((today.month, today.day) < (client_infos.date_naissance.month, client_infos.date_naissance.day))

    # Dictionnaire adapté aux nouvelles clés du MoteurScoring
    dossier_dict = {
        "montant_demande": float(demande.montant_demande),
        "duree_mois": demande.duree_mois,
        "mensualite_estimee": float(demande.mensualite_estimee),
        "revenus_mensuels": float(revenus),
        "charges_existantes": 0, # Mettez à jour si vous ajoutez un champ charge au client
        "statut_professionnel": statut,
        "age": age,
        "incidents_count": 0 # À remplacer par une vraie requête si les incidents sont gérés
    }
    
    # Intégration du garant si l'étudiant en a fourni un
    if hasattr(demande, 'garant'):
        dossier_dict["info_garant"] = {
            "revenus_mensuels": float(demande.garant.revenus_mensuels),
            "charges_existantes": float(demande.garant.charges_existantes)
        }
    return dossier_dict

# ==========================================
# 3. TÂCHE ASYNCHRONE (THREAD)
# ==========================================
def executeur_analyse_background(dossier_id, user_id):
    """
    Simulation Celery : s'exécute en arrière-plan.
    Parfaitement interfacé avec le nouveau scoring_engine.py.
    """
    time.sleep(3) # Simulation du temps de traitement (Gros volume de données)
    
    try:
        dossier = DemandePret.objects.get(id=dossier_id)
        user = User.objects.get(id=user_id)
        
        # 1. Construction des données et appel au moteur
        donnees = construire_dossier_dict(dossier)
        moteur = MoteurScoring()
        resultat = moteur.analyser_dossier(donnees)
        
        # 2. Lecture du nouveau dictionnaire de résultat
        score = resultat.get('score_global', 0)
        classe = resultat.get('classe_risque', 'D')
        decision_moteur = resultat.get('decision_automatique', 'REFUSE')
        erreurs = resultat.get('details_calcul', [])
        fraude = resultat.get('anomalie_detectee', False)
        
        # 3. Sauvegarde des résultats en Base de Données
        ScoreRisque.objects.create(
            demande=dossier, 
            score_global=score,
            classe_risque=classe,
            decision_automatique=decision_moteur,
            # On stocke les erreurs dans un sous-dictionnaire "details" pour le PDF
            details_calcul={"details": erreurs}, 
            anomalie_detectee=fraude
        )

        # 4. Mise à jour du statut final du dossier
        dossier.status = decision_moteur
        dossier.save()
        
        AuditLog.objects.create(
            demande=dossier, 
            auteur=user, 
            action=f"Analyse terminée. Statut: {decision_moteur} (Classe {classe} - Score: {score})"
        )
        
    except Exception as e:
        # Fallback de sécurité si le moteur crash
        try:
            dossier = DemandePret.objects.get(id=dossier_id)
            dossier.status = 'SOUMIS' # Repasse en manuel pour ne pas le bloquer
            dossier.save()
            user = User.objects.get(id=user_id)
            AuditLog.objects.create(demande=dossier, auteur=user, action=f"Erreur technique Thread : {str(e)}")
        except:
            pass

# ==========================================
# 4. SOUMISSION DU DOSSIER
# ==========================================

# ==========================================
# 5. POLLING : VÉRIFICATION DU STATUT AJAX
# ==========================================
@login_required
def verifier_statut(request, dossier_id):
    """Sonde l'état actuel du dossier pendant l'exécution asynchrone."""
    dossier = get_object_or_404(DemandePret, id=dossier_id)
    return JsonResponse({'status': dossier.status})

# ==========================================
# 6. GESTION FRAUDE & DÉROGATIONS
# ==========================================
@login_required
def traiter_fraude(request, dossier_id, action):
    dossier = get_object_or_404(DemandePret, id=dossier_id)
    if action == 'confirmer_refus':
        dossier.status = 'REFUSE'
        messages.error(request, "Dossier refusé.")
    elif action == 'forcer_validation':
        dossier.status = 'VALIDE' 
        messages.success(request, "Dossier validé par dérogation.")
    dossier.save()
    AuditLog.objects.create(demande=dossier, auteur=request.user, action=f"Dérogation Manager: {dossier.status}")
    return redirect('dashboard')

# ==========================================
# 7. GÉNÉRATION PDF AVEC CRYPTAGE
# ==========================================
@login_required
def generer_pdf(request, dossier_id):
    dossier = get_object_or_404(DemandePret, id=dossier_id)
    nom_client = f"{dossier.client.particulier.nom} {dossier.client.particulier.prenom}" if hasattr(dossier.client, 'particulier') else "Entreprise"
    score_obj = ScoreRisque.objects.filter(demande=dossier).last()
    
    # On récupère le dictionnaire stocké en base
    details = score_obj.details_calcul if score_obj else {"details": ["Analyse non disponible."]}

    mot_de_passe = f"RG{dossier.id}"
    enc = StandardEncryption(mot_de_passe, canPrint=1, canModify=0, canCopy=0, canAnnotate=0)

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="RiskGuard_Rapport_{dossier.id}_Securise.pdf"'

    p = canvas.Canvas(response, pagesize=A4, encrypt=enc)
    width, height = A4
    
    # En-tête
    p.setFillColorRGB(0.1, 0.2, 0.4)
    p.rect(0, height - 80, width, 80, fill=True, stroke=False)
    p.setFillColor(colors.white)
    p.setFont("Helvetica-Bold", 18)
    p.drawString(40, height - 50, f"RAPPORT DE RISQUE - STRICTEMENT CONFIDENTIEL")
    
    # Informations générales
    p.setFillColor(colors.black)
    p.setFont("Helvetica-Bold", 12)
    p.drawString(40, height - 120, f"Dossier N° : {dossier.id}")
    p.drawString(40, height - 140, f"Client : {nom_client}")
    p.drawString(40, height - 160, f"Montant demandé : {dossier.montant_demande} FCFA")
    p.drawString(40, height - 180, f"Statut Final : {dossier.status}")
    
    # Résultats du Scoring
    if score_obj:
        p.drawString(40, height - 220, "1. RÉSULTAT DU MOTEUR D'INTELLIGENCE ARTIFICIELLE")
        p.line(40, height - 225, 550, height - 225)
        p.setFont("Helvetica", 11)
        p.drawString(40, height - 250, f"Score Global : {score_obj.score_global} / 100")
        
        classe = getattr(score_obj, 'classe_risque', 'N/A')
        p.drawString(40, height - 270, f"Classe de Risque : CLASSE {classe}")
        
        # Alertes et logs (les erreurs remontées par le nouveau moteur)
        p.setFont("Helvetica-Bold", 12)
        p.drawString(40, height - 310, "2. DÉTAIL DE L'ANALYSE ET PÉNALITÉS")
        p.line(40, height - 315, 550, height - 315)
        
        p.setFont("Helvetica", 10)
        y = height - 340
        
        # On boucle sur la liste des erreurs/règles déclenchées
        liste_erreurs = details.get('details', [])
        if not liste_erreurs:
            p.drawString(50, y, "- Excellent profil. Aucune anomalie détectée.")
        else:
            for msg in liste_erreurs:
                p.drawString(50, y, f"- {msg}")
                y -= 20
                if y < 50:
                    p.showPage()
                    y = height - 50
                    p.setFont("Helvetica", 10)
    
    # Footer
    p.setFont("Helvetica-Oblique", 8)
    p.drawString(40, 30, "Document généré par RiskGuard 360 - Fichier crypté (AES) et audité.")
    
    p.showPage()
    p.save()
    return response

# ==========================================
# 8. DÉTAILS ET AUDIT
# ==========================================
@login_required
def detail_dossier(request, dossier_id):
    dossier = get_object_or_404(DemandePret, id=dossier_id)
    est_manager = request.user.groups.filter(name='Manager').exists()
    documents = PieceJustificative.objects.filter(demande=dossier)
    score = ScoreRisque.objects.filter(demande=dossier).last()
    logs = AuditLog.objects.filter(demande=dossier).order_by('-date_action')
    client_infos = dossier.client.particulier if hasattr(dossier.client, 'particulier') else None

    return render(request, 'risk_app/detail_dossier.html', locals())

@login_required
def registre_audit(request):
    if not request.user.groups.filter(name='Manager').exists():
        messages.error(request, "Accès refusé. Cette section est strictement réservée à la Direction.")
        return redirect('dashboard')
    logs = AuditLog.objects.all().order_by('-date_action')
    return render(request, 'risk_app/registre_audit.html', {'logs': logs})




import json
import threading
import time
from datetime import date
from django.utils import timezone
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.db.models import Count, Sum

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.pdfencrypt import StandardEncryption

from .models import DemandePret, ScoreRisque, AuditLog, PieceJustificative, TypeDocument, Particulier, Incident
from .forms import ParticulierForm, DemandePretForm, GarantForm, DocumentForm, CompteBancaireForm
from .logic.scoring_engine import MoteurScoring

# [ ... Conservez vos fonctions dashboard, construire_dossier_dict, executeur_analyse_background ... ]

@login_required
def nouveau_client(request):
    """Création d'un client (CRM) et de son compte bancaire initial avec historique."""
    if request.method == 'POST':
        client_form = ParticulierForm(request.POST, prefix='client')
        compte_form = CompteBancaireForm(request.POST, prefix='compte')

        if client_form.is_valid() and compte_form.is_valid():
            try:
                client = client_form.save()
                
                compte = compte_form.save(commit=False)
                compte.client = client
                compte.date_ouverture = timezone.now().date() 
                compte.save()

                # --- NOUVEAU : Création de l'historique d'incidents ---
                nb_incidents = compte_form.cleaned_data.get('incidents_historique')
                if nb_incidents and nb_incidents > 0:
                    for _ in range(int(nb_incidents)):
                        Incident.objects.create(
                            compte=compte,
                            description="Incident déclaré à l'ouverture de compte (Historique)",
                            date_incident=timezone.now().date()
                        )

                messages.success(request, f"✅ Le client {client.nom} {client.prenom} a été créé avec succès !")
                return redirect('nouveau_dossier') 
            except Exception as e:
                messages.error(request, f"Erreur lors de l'enregistrement : {e}")
        else:
            messages.error(request, "Le formulaire contient des erreurs. Veuillez vérifier les champs.")
    else:
        client_form = ParticulierForm(prefix='client')
        compte_form = CompteBancaireForm(prefix='compte')

    return render(request, 'risk_app/nouveau_client.html', locals())

@login_required
def nouveau_dossier(request):
    """Création d'un dossier de prêt dynamique."""
    # --- NOUVEAU : Préparation du dictionnaire JSON pour le Javascript ---
    tous_clients = Particulier.objects.all()
    client_status_map = {str(c.id): c.statut_professionnel for c in tous_clients}
    client_status_json = json.dumps(client_status_map)

    if request.method == 'POST':
        pret_form = DemandePretForm(request.POST, prefix='pret')
        garant_form = GarantForm(request.POST, prefix='garant')
        doc_form = DocumentForm(request.POST, request.FILES, prefix='doc')

        if pret_form.is_valid():
            try:
                pret = pret_form.save(commit=False)
                pret.conseiller = request.user
                pret.status = 'EN_ANALYSE' 
                pret.save()

                # On vérifie le statut du client pour savoir s'il faut sauver le garant
                client_particulier = pret.client
                if client_particulier.statut_professionnel == 'ETUDIANT' and garant_form.is_valid():
                    if garant_form.cleaned_data.get('nom_complet'):
                        garant = garant_form.save(commit=False)
                        garant.demande = pret
                        garant.save()

                fichiers = request.FILES.getlist('doc-fichiers')
                for f in fichiers:
                    PieceJustificative.objects.create(demande=pret, fichier=f, type_document='AUTRE', est_valide=True)

                AuditLog.objects.create(demande=pret, auteur=request.user, action="Création du dossier de prêt.")
                
                thread = threading.Thread(target=executeur_analyse_background, args=(pret.id, request.user.id))
                thread.start()

                messages.success(request, "✅ Demande de prêt soumise avec succès !")
                return redirect('dashboard')
            except Exception as e:
                messages.error(request, f"Erreur : {e}")
        else:
            messages.error(request, "Le formulaire contient des erreurs.")
    else:
        pret_form = DemandePretForm(prefix='pret')
        garant_form = GarantForm(prefix='garant')
        doc_form = DocumentForm(prefix='doc')

    return render(request, 'risk_app/nouveau_dossier.html', locals())

# [ ... Conservez le reste de vos vues (verifier_statut, traiter_fraude, etc) ... ]



def rapport_projet(request):
    """Vue pour afficher la documentation et l'analyse."""
    return render(request, 'risk_app/rapport.html')