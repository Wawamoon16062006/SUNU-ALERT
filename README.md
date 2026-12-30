<div align="center">

# 🌊 SUNU ALERT

### Anticiper l'eau, protéger les familles

Agent IA de prévention des inondations au Sénégal, en **français**, **wolof** et **anglais**.

`Hackathon Agents IA ISI 2026`

</div>

> [!WARNING]
> Les niveaux d'eau sont **simulés**. SUNU ALERT n'est pas une alerte officielle et ne prévient pas les secours.
> En cas de danger, appelez le **18** ou le **1818**.

---

## ✨ Fonctionnalités

| Pour les habitants | Pour l'administrateur |
|---|---|
| 🗺️ Carte et niveau de risque des quartiers | 📋 Suivi des demandes d'aide |
| 💬 Assistant **Sunu** (questions, conseils, météo) | 📍 Carte des demandes |
| 🚨 Alerte automatique en cas de risque élevé | ✅ Validation ou rejet des signalements |
| 📣 Signalement d'une inondation | 🔢 Compteurs mis à jour automatiquement |
| 🆘 Demande d'aide (SOS) | 🔐 Accès réservé au rôle `admin` |

**Alerte automatique :** quand le quartier affiché passe au risque élevé, une fenêtre rouge s'ouvre, une sirène retentit, le navigateur envoie une notification et Sunu écrit un message. La page doit rester ouverte.

## 🧠 Comment ça marche

```mermaid
flowchart LR
    U([👤 Habitant]) --> APP[Application Gradio]
    A([🔐 Admin]) --> APP
    APP --> AG[Agent Sunu]
    AG --> LLM[Modèle gpt-oss-20b via Groq]
    AG --> METEO[Météo Open-Meteo]
    AG --> API[API FastAPI]
    APP --> API
    API --> DB[(MySQL)]
```

**Niveau de risque :** il est calculé par des règles simples, et le plus grave des deux critères l'emporte.

| Niveau | Eau (par rapport au seuil d'alerte) | Pluie sur 24 h |
|---|---|---|
| 🟢 Faible | moins de 75 % | moins de 50 mm |
| 🟠 Modéré | de 75 % à moins de 100 % | de 50 à moins de 80 mm |
| 🔴 Élevé | 100 % ou plus | 80 mm ou plus |

## 🚀 Installation (Windows, PowerShell)

**Prérequis :** Python **3.11 à 3.14** (pas 3.15), MySQL 8 et une clé gratuite [Groq](https://console.groq.com/keys).

**1. Installer les dépendances**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.exemple .env
```

**2. Remplir `.env`** : `GROQ_API_KEY`, `SUNU_AGENT_TELEPHONE` et `SUNU_AGENT_MOT_DE_PASSE`.

**3. Créer la base de données**

```powershell
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS sunu_alert"
mysql -u root -p sunu_alert -e "source sunu_structure.sql"
.\.venv\Scripts\python.exe ajouter_quartiers.py
```

## ▶️ Lancement

**Fenêtre 1 : l'API**

```powershell
$env:MYSQL_PASSWORD = 'votre_mot_de_passe'
.\.venv\Scripts\python.exe -m uvicorn communication.main:app --port 8001
```

La première fois, créez le compte de l'agent sur http://127.0.0.1:8001/docs avec `POST /inscription`.

**Fenêtre 2 : l'application**

```powershell
.\.venv\Scripts\python.exe app.py
```

Ouvrez **http://127.0.0.1:7860**.

## 🔑 Connexion

- **Habitant :** « Créer un compte », puis « Se connecter ».
- **Administrateur :** onglet **🔐 Admin**, avec le téléphone et le mot de passe d'un compte dont le rôle est `admin` :

```sql
UPDATE utilisateurs SET role = 'admin' WHERE telephone = 'VOTRE_NUMERO';
```

## 🎬 Essayer l'alerte

Choisissez un quartier, cliquez sur **Zone calme**, puis sur **Seuil dépassé** sous la carte.

## 📁 Structure du projet

| Fichier | Rôle |
|---|---|
| `app.py` | Application principale (Gradio) |
| `connexion.py`, `comptes.py` | Page de connexion et comptes habitants |
| `alerte.py` | Alerte automatique |
| `admin.py` | Fonctions de la page administrateur |
| `agent.py`, `outils.py` | L'agent Sunu et ses outils |
| `flood_risk.py` | Calcul du niveau de risque |
| `classer_urgence.py` | Détection des messages urgents |
| `modele_risque.py`, `predire_sur.py` | Modèle de risque (expérimental) |
| `communication/` | API FastAPI |
| `dataset.json` | Mesures simulées de 64 quartiers |

## 🔒 Sécurité

Ne publiez jamais `.env`, `sunu.db`, les copies de la base ni de vrais numéros de téléphone.

## ⚠️ Limites

- Pas de capteurs réels : les mesures sont simulées.
- Pas d'alerte par SMS ou WhatsApp.
- La page administrateur et une partie des messages sont en français.
- Les traductions en wolof restent à relire par un locuteur.

## 👥 Équipe Codex

| Membre | Rôle | Contribution |
|---|---|---|
| **Assitan Sacko** (cheffe) | Réseaux et Télécommunications | API FastAPI, alertes et notifications, quartiers proches, données géographiques, demande d'assistance simulée |
| **Awa Diawara** | Data Science (membre B) | Évaluation du risque d'une zone, base de données, administration |
| **Dalal Chafei Djallel** | Data Science (membre A) | Préparation des données, modèle de prédiction, classificateur de messages urgents |
| **Abbas Keita** | Génie logiciel | Agent IA Sunu et interface |

Des outils d'IA ont servi d'aide au développement.
