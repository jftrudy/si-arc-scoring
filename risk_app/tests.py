from django.test import TestCase
from .logic.scoring_engine import MoteurScoring

class RiskEngineTests(TestCase):
    def setUp(self):
        # On initialise le moteur avant chaque test
        self.moteur = MoteurScoring()

    def test_cas_nominal_valide(self):
        """Test 1: Un salarié 'parfait' (Ratio 20%)"""
        dossier = {
            "statut_professionnel": "SALARIE",
            "revenus_mensuels": 500_000,
            "montant_demande": 2_000_000,
            "duree_mois": 24,
            "mensualite_estimee": 100_000, # 20% des revenus
            "age_client": 30
        }
        resultat = self.moteur.analyser_dossier(dossier)
        
        # On s'attend à ce que ce soit VALIDE
        self.assertEqual(resultat['decision'], "VALIDE")
        print("✅ Test Salarié OK")

    def test_refus_ratio_eleve(self):
        """Test 2: Un salarié trop gourmand (Ratio 50%)"""
        dossier = {
            "statut_professionnel": "SALARIE",
            "revenus_mensuels": 500_000,
            "montant_demande": 10_000_000,
            "duree_mois": 12,
            "mensualite_estimee": 250_000, # 50% des revenus !
            "age_client": 30
        }
        resultat = self.moteur.analyser_dossier(dossier)
        
        # On s'attend à un REFUS
        self.assertEqual(resultat['decision'], "REFUS")
        print("✅ Test Refus Ratio OK")

    def test_etudiant_sans_garant(self):
        """Test 3: Un étudiant qui a oublié son garant"""
        dossier = {
            "statut_professionnel": "ETUDIANT",
            "niveau_etude": "MASTER",
            "montant_demande": 1_000_000,
            "mensualite_estimee": 50_000,
            "age_client": 22
            # PAS DE CLE 'info_garant'
        }
        resultat = self.moteur.analyser_dossier(dossier)
        
        # Doit être refusé car garant obligatoire
        self.assertEqual(resultat['decision'], "REFUS")
        print("✅ Test Étudiant Sans Garant OK")

    def test_entreprise_incoherente(self):
        """Test 4: Une petite entreprise qui demande trop (Fraude)"""
        dossier = {
            "statut_professionnel": "ENTREPRISE",
            "chiffre_affaires": 10_000_000, # Petit CA
            "montant_demande": 200_000_000,  # Demande énorme !
            "age_client": 5
        }
        resultat = self.moteur.analyser_dossier(dossier)
        
        # Le plafond devrait bloquer -> ALERTE_FRAUDE ou REFUS selon ta logique
        self.assertIn(resultat['decision'], ["ALERTE_FRAUDE", "REFUS"])
        print("✅ Test Entreprise Fraude OK")