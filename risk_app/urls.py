from django.urls import path
from . import views

urlpatterns = [
    # 1. La page d'accueil (Dashboard)
    path('', views.dashboard, name='dashboard'),
    
    # 2. La page de création de dossier
    path('nouveau/', views.nouveau_dossier, name='nouveau_dossier'),

    # 3. L'API POUR LE POLLING ASYNCHRONE (Remplace l'ancien lancer_analyse)
    path('api/statut/<int:dossier_id>/', views.verifier_statut, name='verifier_statut'),

    # 4. L'action de gestion de fraude (Manager uniquement)
    path('fraude/<int:dossier_id>/<str:action>/', views.traiter_fraude, name='traiter_fraude'),

    # 5. La génération du PDF sécurisé
    path('rapport-pdf/<int:dossier_id>/', views.generer_pdf, name='generer_pdf'),

    # 6. Détails du dossier
    path('dossier/<int:dossier_id>/', views.detail_dossier, name='detail_dossier'),

    # 7. Registre d'audit
    path('audit/', views.registre_audit, name='registre_audit'),

    # Page de création d'un nouveau client (CRM)
    path('client/nouveau/', views.nouveau_client, name='nouveau_client'),

    path('rapport/', views.rapport_projet, name='rapport_projet'),
]