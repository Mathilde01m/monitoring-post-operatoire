import requests

OLLAMA_URL = "http://ollama_server:11434/api/generate"
MODEL_NAME = "mistral"

def generate_medical_summary(profile_data: dict, metrics_data: dict) -> str:
    # Récupération sécurisée des données
    glycemie = metrics_data.get('blood_sugar_level', 'Inconnue')
    sys = metrics_data.get('systolic_bp', 'Inconnue')
    dia = metrics_data.get('diastolic_bp', 'Inconnue')
    cholesterol = metrics_data.get('cholesterol', 'Inconnu')
    risque = profile_data.get('risk_score', 0) * 100

    # TON PROMPT EXACT (Intact, avec toutes les règles médicales)
    prompt = f"""Tu es un médecin spécialiste du diabète.
Analyse les données de ce patient diabétique connu :
- Glycémie : {glycemie} mg/dL
- Tension : {sys}/{dia} mmHg
- Cholestérol : {cholesterol} mg/dL
- Risque cardio : {risque:.1f}%

RÈGLES CLINIQUES ABSOLUES :
- Une urgence immédiate (hôpital) n'est déclenchée QUE si la glycémie > 250 ou la tension > 180/110.
- Un cholestérol élevé (ex: 290) ou un risque cardio à 50% sont des problèmes CHRONIQUES. Cela nécessite une "surveillance en consultation", PAS les urgences.

INSTRUCTION DE FORMAT (CRITIQUE) :
Rédige un bilan de 12 mots maximum.
NE JUSTIFIE PAS. N'EXPLIQUE PAS. Ne dis jamais "Cette note indique". Donne juste le constat et la recommandation.

EXEMPLES DE RÉPONSES ATTENDUES :
"Glycémie stable. Cholestérol élevé nécessitant une adaptation du traitement en consultation."
"Hyperglycémie critique et hypertension. Urgence médicale immédiate."
"Constantes sous contrôle. Poursuivre le traitement actuel."

RÉPONSE :"""

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        # LE BOUCLIER ANTI-ANGLAIS : Instruction système prioritaire
        "system": "Tu es un médecin expert français. L'utilisation de l'anglais est STRICTEMENT INTERDITE. Ne traduis jamais tes phrases. Parle uniquement français.",
        "stream": False,
        "options": {
            "temperature": 0.1, 
            "num_predict": 30
        }
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=30)
        if response.status_code == 200:
            reponse_ia = response.json().get("response", "").strip()

            # --- NETTOYAGE AU BAZOOKA ---
            
            # 1. On supprime les traductions anglaises que Mistral met souvent entre parenthèses
            if "(" in reponse_ia:
                reponse_ia = reponse_ia.split("(")[0].strip()

            # 2. On coupe les justifications bavardes
            mots_interdits = ["Cette note", "Explication", "En résumé", "Cela signifie"]
            for mot in mots_interdits:
                if mot in reponse_ia:
                    reponse_ia = reponse_ia.split(mot)[0].strip()

            # 3. On nettoie la ponctuation parasite (guillemets, sauts de ligne)
            reponse_ia = reponse_ia.replace('"', '').replace('\n', ' ')

            return reponse_ia
            
        return "Analyse automatique indisponible."
    except Exception:
        return "Erreur de connexion avec l'unité d'analyse."