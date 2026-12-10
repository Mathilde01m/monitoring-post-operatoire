# monitoring-post-operatoire

Module : IOT / Santé / Intelligence artificielle
Nathan, Mathilde, Imène

# Projet Monitoring Post-Opératoire

Projet Epitech MBA1 - Mars 2026
Ce projet a pour but de concevoir une infrastructure** ****IoT (Internet des Objets)** complète capable de surveiller les constantes vitales d'un patient en temps réel.

L'enjeu est triple :

1. **Collecter :** Simuler des capteurs médicaux (pouls et oxygène) transmettant des données via le protocole standard** ** **MQTT** .
2. **Analyser :** Utiliser le** ****Machine Learning** pour détecter automatiquement des anomalies de santé grâce à un modèle prédictif entraîné sur l'historique des données.
3. **Alerter :** Visualiser ces informations sur un** ****Dashboard interactif** permettant au personnel soignant de réagir instantanément en cas d'alerte détectée par l'intelligence artificielle.

# Vision & Objectifs principaux

Les 6 profils de patients :

Nous simulons et analysons les données pour trois tranches d'âge (avec un homme et une femme par catégorie pour la diversité des données) :

1. **Jeunes (18-35 ans) :** Métabolisme actif, plages de tolérance plus larges.
2. **Âges avancés (45-65 ans) :** Surveillance des premiers signes de fatigue cardiaque ou respiratoire.
3. **Personnes âgées (75+ ans) :** Fragilité accrue, seuils d'alerte plus sensibles.

#### - 3 États de Santé

Pour chaque profil, notre modèle de Machine Learning devra classer le flux de données en :

* 🟢** ****Stable :** Constantes dans les normes physiologiques du profil.
* 🟡** ****À surveiller :** Dérive légère ou instabilité nécessitant une attention (pré-alerte).
* 🔴** ****Critique :** Rupture des constantes, danger immédiat détecté par l'IA.

---

### Déploiement

Le déploiement se fera en** ****micro-services locaux** qui communiquent de façon fluide :

* **Génération ciblée :** Le simulateur injectera des "scénarios" spécifiques à chaque profil dans le flux MQTT.
* **Traitement intelligent :** L'IA recevra l'ID du profil en même temps que la donnée pour appliquer le bon filtre de décision.
* **Interface adaptative :** Le Dashboard  changera de couleur et de recommandations selon l'état (Stable/Surveiller/Critique).

#### 2. Avec quels outils ?

| Composant               | Technologie                                                                                                            |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| **Communication** | **MQTT (Mosquitto)** pour un transfert de données sans latence.                                                 |
| **Cerveau IA**    | **Python (Scikit-Learn)** avec un modèle de classification type *Logistic Regression* ou  *Random Forest* . |
| **Visualisation** | **React** pour un rendu web dynamique et interactif.                                                         |
| **Data Engine**   | **Pandas & Numpy** pour le traitement des signaux vitaux en temps réel.<br />                                   |

## Comment ? 



| Étape      | Phase                   | Tâche Principale                                                                         | Responsable | Livrable                           |
| ----------- | ----------------------- | ----------------------------------------------------------------------------------------- | ----------- | ---------------------------------- |
| **1** | **Fondations**    | Configuration du**Docker Compose** (Mosquitto + InfluxDB) et du dépôt Git.        |             | `docker-compose.yml`fonctionnel. |
| **2** | **Production**    | Finalisation du**Simulateur** avec les 6 profils (genres et tranches d'âge).       |             | `main.py` (Simulateur).          |
| **3** | **Data**          | Création du script**Bridge** pour stocker les flux MQTT dans  **InfluxDB** . |             | Données archivées en base.       |
| **4** | **IA (Training)** | Génération d'un historique CSV pour**entraîner le modèle**Scikit-Learn.         |             | Modèle ML (.pkl) prêt.           |
| **5** | **UI (Visuel)**   | Développement du**Dashboard Streamlit** connecté à InfluxDB.                     |             | Graphiques temps réel.            |
| **6** | **Intelligence**  | Affichage des**prédictions d'états** (Stable/A surveiller/Critique) sur l'UI.     |             | Système d'alerte complet.         |

### Répartition des Pôles Techniques

| Pôle                      | Missions de développement                                                                      | Responsable |
| -------------------------- | ----------------------------------------------------------------------------------------------- | ----------- |
| **IoT & Infra**      | Gestion de la chaîne : Simulateur -> MQTT -> InfluxDB. Dockerisation complète.                |             |
| **Machine Learning** | Préparation des données, entraînement de l'algorithme et création du service de diagnostic. |             |
| **Frontend (UI)**    | Design de l'interface médecin, affichage des courbes et gestion visuelle des alertes.          |             |

Exporter vers Sheets

Questions ?

- pour les données patients, devons-nous obligatoirement utiliser un dataset existant (type fichier CSV/Kaggle) ou est-il préférable de coder un simulateur IoT en Python qui génère les flux de données en temps réel ?
- au niveau du visuel, il faut une side dashboard et une side simulateur ?
- confirmer avec intervenant pour l'IA à utiliser ( sert uniquement à synthétiser les données en texte ? )
- exemple de code pour simulateur est ce la bonne voie ou pas ? ( voir simulateur)


Schéma Architecture

Bridge CSV : script qui transforme tes messages MQTT en un fichier "mémoire" pour ton IA.

```mermaid
graph TD
    %% Couche Production
    subgraph "Couche IoT"
        Sim[Simulateur Capteurs] -- "Publie (BPM/SpO2)" --> Broker{MQTT Broker}
    end

    %% Couche Intelligence
    subgraph "Couche IA & Data"
        Broker -- "Souscrit" --> Bridge[Bridge CSV]
        Bridge --> CSV[(data.csv)] 
        CSV --> ML[Modèle ML / Logistic Regression]
    end

    %% Couche Présentation
    subgraph "Couche UI"
        Broker -- "Souscrit" --> UI[Dashboard Streamlit]
        ML -- "Analyse & Alertes" --> UI
    end

    %% Styles
    style Broker fill:#f9f,stroke:#333,stroke-width:2px
    style ML fill:#bbf,stroke:#333,stroke-width:2px
    style UI fill:#bfb,stroke:#333,stroke-width:2px
```

* **Simulation** : Les données vitales sont générées et envoyées au Broker.
* **Stockage** : Les messages sont interceptés pour créer un dataset historique.
* **Intelligence** : Le modèle apprend des données passées pour prédire les risques futurs.
* **Visualisation** : L'interface affiche les courbes en direct et les alertes prédictives.

## Installation & Lancement

1. **Environnement virtuel** :
   **Bash**

   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. **Dépendances** :
   **Bash**

   ```
   pip install -r requirements.txt
   ```
3. **Lancement** :
   **Bash**

   ```
   bash start.sh
   ```
