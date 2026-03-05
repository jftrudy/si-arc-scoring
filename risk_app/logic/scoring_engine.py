import datetime

# --- CONFIGURATION DES RÈGLES MÉTIER ---
SEUIL_RATIO_ALERTE = 0.33     # 33% max d'endettement standard
SEUIL_RATIO_CRITIQUE = 0.45   # 45% = Refus automatique
AGE_LIMITE_FIN_PRET = 75      # Limite d'âge à la fin du prêt

class MoteurScoring:
    """
    Moteur de décision indépendant.
    Reçoit un dictionnaire 'dossier' et retourne un résultat détaillé.
    """

    def __init__(self):
        self.erreurs = []
        self.score_global = 100
        self.alerte_fraude = False

    def analyser_dossier(self, dossier):
        self.erreurs = []
        self.score_global = 100
        self.alerte_fraude = False

        # --- 1. EXTRACTION DES DONNÉES ---
        montant = float(dossier.get('montant_demande', 0))
        duree = int(dossier.get('duree_mois', 0))
        mensualite = float(dossier.get('mensualite_estimee', 0))
        revenus = float(dossier.get('revenus_mensuels', 0))
        charges = float(dossier.get('charges_existantes', 0))
        statut = dossier.get('statut_professionnel', 'SANS_EMPLOI')
        age = int(dossier.get('age', 30))
        incidents = int(dossier.get('incidents_count', 0)) # Historique bancaire

        # --- 2. VÉRIFICATION DE COHÉRENCE / FRAUDE (Règle du PDF) ---
        # Un étudiant ou sans emploi qui demande une somme faramineuse (ex: > 5 000 000 FCFA)
        if statut in ['ETUDIANT', 'SANS_EMPLOI'] and montant > 5000000:
            self.alerte_fraude = True
            self.erreurs.append(f"ALERTE COHÉRENCE : Montant demandé ({montant} FCFA) décorrélé du statut {statut}.")
            self.score_global -= 50

        # --- 3. ANALYSE DU RATIO D'ENDETTEMENT (Pondération) ---
        if revenus > 0:
            ratio_futur = (mensualite + charges) / revenus
        else:
            ratio_futur = 1.0 # Si pas de revenus, endettement max

        if ratio_futur > SEUIL_RATIO_CRITIQUE:
            self.erreurs.append(f"Endettement critique ({round(ratio_futur*100)}% > {SEUIL_RATIO_CRITIQUE*100}%)")
            self.score_global -= 40
        elif ratio_futur > SEUIL_RATIO_ALERTE:
            self.erreurs.append(f"Endettement élevé ({round(ratio_futur*100)}% > {SEUIL_RATIO_ALERTE*100}%)")
            self.score_global -= 20
        elif ratio_futur < 0.20:
            self.erreurs.append("Excellent ratio d'endettement (< 20%)")
            # Bonus de points
        else:
            self.erreurs.append(f"Ratio d'endettement acceptable ({round(ratio_futur*100)}%)")

        # --- 4. ANALYSE DU STATUT PROFESSIONNEL ---
        if statut == 'FONCTIONNAIRE':
            pass # Profil très sûr, pas de pénalité
        elif statut == 'SALARIE':
            self.score_global -= 5
        elif statut in ['INDEPENDANT', 'ENTREPRISE']:
            self.score_global -= 15
            self.erreurs.append("Statut à revenus variables (Indépendant/Entreprise)")
        elif statut in ['ETUDIANT', 'RETRAITE']:
            self.score_global -= 20
            self.erreurs.append(f"Statut spécifique ({statut}) : Vérifier les garanties")
        else: # SANS EMPLOI
            self.score_global -= 35
            self.erreurs.append("Profil sans emploi régulier")

        # --- 5. ANALYSE DE L'ÂGE ---
        duree_annees = duree / 12
        age_fin_pret = age + duree_annees
        if age_fin_pret > AGE_LIMITE_FIN_PRET:
            self.score_global -= 30
            self.erreurs.append(f"Âge de fin de prêt trop avancé ({round(age_fin_pret)} ans > {AGE_LIMITE_FIN_PRET})")

        # --- 6. HISTORIQUE BANCAIRE (Incidents) ---
        if incidents > 0:
            penalite = incidents * 15
            self.score_global -= penalite
            self.erreurs.append(f"Historique dégradé : {incidents} incident(s) de paiement (-{penalite} pts)")

        # --- 7. DÉTERMINATION DE LA DÉCISION ET CLASSE DE RISQUE ---
        # On s'assure que le score reste entre 0 et 100
        self.score_global = max(0, min(100, self.score_global))

        if self.alerte_fraude:
            classe_risque = 'F'
            decision = 'ALERTE_FRAUDE'
        elif self.score_global >= 80:
            classe_risque = 'A'
            decision = 'VALIDE'
        elif self.score_global >= 60:
            classe_risque = 'B'
            decision = 'VALIDE'
        elif self.score_global >= 40:
            classe_risque = 'C'
            decision = 'REFUSE' # ou 'EN_ATTENTE' si vous voulez une revue manuelle
        else:
            classe_risque = 'D'
            decision = 'REFUSE'

        return {
            "score_global": self.score_global,
            "classe_risque": classe_risque,
            "decision_automatique": decision,
            "details_calcul": self.erreurs,
            "anomalie_detectee": self.alerte_fraude,
            "date_calcul": datetime.datetime.now().isoformat()
        }