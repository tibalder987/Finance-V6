# Patrimoine Cockpit V6

Cockpit patrimonial local / Render-ready.

## Lancement local

```bash
cd patrimoine-cockpit-v6
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Ouvrir :

```bash
http://127.0.0.1:8000
```

## Déploiement Render

Build command :

```bash
pip install -r requirements.txt
```

Start command :

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

## Fonctionnalités V6

- FastAPI + SQLite
- Front premium desktop-first
- Seed data de la stratégie 360 000 €
- Import Excel Bourse Direct
- Champ plateforme
- Champ Yahoo Symbol pour récupération de prix
- Bouton Refresh prix via Yahoo Finance
- Ajout / modification / suppression de positions
- Export CSV et Excel
- Snapshots mensuels
- Graphiques Chart.js : donuts, barres, courbes, waterfall simplifié, heatmap risque
- Scénario de stress par briques

## Important Render Free

Le filesystem Render Free est éphémère. Les données SQLite peuvent être perdues après redeploy/restart.
Pour un usage durable :
- passer sur Render avec disque persistant,
- ou migrer vers Postgres.
