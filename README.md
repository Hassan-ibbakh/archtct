# Agent IA – Métré du gros œuvre (version web)

Application web multi-entreprises : dépôt des plans BET (PDF vectoriels ou scannés, images), lecture automatique
(nomenclatures, repères, quantités écrites, OCR), métré assisté des 13 postes du gros œuvre, bordereau des prix,
DQE en dirhams, audit des pièces manquantes et export Excel avec formules.

Le calcul est celui de la version bureau V14 : le moteur `agent_metre` est repris tel quel (sans l'interface Qt)
et exposé par une API. Les règles métier restent les mêmes : aucune quantité inventée, une donnée manquante est
signalée, et le total du projet ne s'affiche que si tous les postes sont quantifiés et chiffrés.

## Architecture

```
navigateur ── React 19 + TypeScript (Vite)
   │  /api (JSON, jeton JWT)
   ▼
FastAPI ── routers : auth, projets/documents/analyses, métré, BPU, DQE, audit, export
   │            services : analyse en arrière-plan (file de threads, progression, annulation)
   │            agent_metre : lecture (PyMuPDF, OpenCV, Tesseract), calcul, audit
   ▼
SQLAlchemy ── SQLite (développement) / PostgreSQL (production)
stockage   ── data/fichiers/projets/<projet>/<document>/<plan>
```

| Dossier | Contenu |
|---|---|
| `backend/agent_metre/` | Moteur métier V14 (lecture des plans, métré assisté, récapitulatif, audit) |
| `backend/app/` | API FastAPI : `config`, `models`, `schemas`, `security`, `deps`, `storage`, `routers/`, `services/` |
| `backend/tests/` | Tests de l'API (parcours complet sur le plan de test, isolation entre entreprises, dépôts refusés) |
| `frontend/src/` | Interface : `pages/` (connexion, projets, projet) et `components/` (plans, métré, BPU, DQE, audit) |
| `exemples/` | Plans de test vectoriel et scanné, avec les résultats attendus |

Chaque entreprise a ses utilisateurs, ses projets et son bordereau des prix. Un utilisateur ne voit jamais les données
d'une autre entreprise (réponse 404, testée).

## Installation (développement, Windows)

Prérequis : Python 3.12 ou plus, Node.js 20 ou plus, et Tesseract OCR avec le français pour les plans scannés
(`C:\Program Files\Tesseract-OCR`, détecté automatiquement).

```bat
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
cd ..\frontend
npm install
```

Lancement : double-cliquer sur **`DEMARRER_DEV.cmd`**. Il ouvre l'API sur http://localhost:8000 (documentation
interactive : http://localhost:8000/api/docs) et l'interface sur http://localhost:5173.

À la première ouverture, créez un compte entreprise. Un essai rapide : créer un projet, déposer
`exemples/PLANS_TEST_SCANNE.pdf`, lancer l'analyse, puis dans « Métré assisté » cliquer sur « Reprendre les semelles
lues sur les plans ». Le résultat attendu est 14,04 m³ de béton de semelles (voir `exemples/RESULTATS_ATTENDUS.txt`).

## Tests

```bat
cd backend
set PYTHONUTF8=1
.venv\Scripts\python -m pytest -q
cd ..\frontend
npm run build
```

`npm run build` fait d'abord la vérification des types TypeScript, puis la compilation.

## Production (Docker)

```bash
cp .env.example .env        # renseigner POSTGRES_PASSWORD et METRE_SECRET_KEY
docker compose up -d --build
```

L'application est servie sur http://localhost:8080 :

- nginx sert l'interface et relaie `/api` ;
- l'API tourne avec Tesseract (français et anglais) ;
- PostgreSQL stocke les données ;
- deux volumes persistants : `pgdata` pour la base, `fichiers` pour les plans.

Mettre un HTTPS devant (reverse proxy ou hébergeur) avant une ouverture sur Internet.

Sans Docker, on peut aussi servir `frontend/dist` directement par FastAPI après `npm run build` : une seule
adresse, http://localhost:8000.

## En ligne : Vercel + Supabase

Adresse : https://agent-metre-gros-oeuvre.vercel.app

| Élément | Où | Détail |
|---|---|---|
| Interface | Vercel | Fichiers statiques de `frontend/dist`, servis par le CDN |
| API | Vercel | Fonction Python `api/index.py`, région `dub1` (Dublin) à côté de la base. Dépendances : `requirements.txt` à la racine ; configuration : `vercel.json` |
| Base de données | Supabase | PostgreSQL, par le pooler en mode transaction (port 6543). RLS activée sur toutes les tables |
| Plans | Supabase Storage | Bucket privé `plans`. Le navigateur y dépose directement par lien signé, jusqu'à 50 Mo par plan |

Variables d'environnement du projet Vercel (production) :

- `METRE_SECRET_KEY`
- `METRE_DATABASE_URL`
- `METRE_SUPABASE_URL`
- `METRE_SUPABASE_CLE_SERVICE` (clé secrète `sb_secret_…`, côté serveur uniquement)

**Rebrancher Supabase ou changer de projet :**

1. Remplir `.env.supabase` (jamais versionné).
2. Lancer `backend\.venv\Scripts\python outils\brancher_supabase.py --vercel`. Le script vérifie la base, crée
   les tables et la RLS, teste le stockage, puis enregistre les variables dans Vercel.
3. Redéployer avec `vercel deploy --prod`.

**Pourquoi la RLS :** Supabase expose le schéma `public` par une API REST accessible avec la clé publique.
La RLS sans règle y bloque tout accès. L'API se connecte en propriétaire des tables et n'est pas concernée.

Limites sur Vercel :

- **OCR embarqué.** Vercel ne fournit pas Tesseract. `vercel-ocr.sh` l'installe pendant le build : Tesseract
  5.5, paquets Amazon Linux 2023, langues française et anglaise. Le script copie dans `backend/ocr/` le
  binaire, ses bibliothèques, les langues et les fichiers de configuration (dont `configs/tsv`), en tout 29 Mo.
  `api/index.py` le branche au démarrage. Mesure faite : LOT 35 scanné à 300 dpi (14 pages), analysé en 33 s,
  8 semelles sur 8.
- **Durée d'analyse.** L'analyse se fait pendant la requête, 300 s au maximum. Une analyse coupée passe en
  « Erreur » après 6 minutes et peut être relancée.
- **Dépôts abandonnés.** Un dépôt commencé puis abandonné (lien signé utilisé sans confirmation) laisse un
  fichier orphelin dans le bucket.

## Configuration

Variables d'environnement préfixées `METRE_` (ou fichier `backend/.env`) :

| Variable | Défaut | Rôle |
|---|---|---|
| `METRE_DATABASE_URL` | SQLite `backend/data/metre.db` | Ex. `postgresql+psycopg://user:mdp@hote:5432/metre` |
| `METRE_SECRET_KEY` | clé de développement | **Obligatoire en production**, 32 caractères minimum (avertissement au démarrage sinon) |
| `METRE_STOCKAGE_DIR` | `backend/data/fichiers` | Dossier des plans déposés |
| `METRE_JETON_MINUTES` | 720 | Durée d'une session |
| `METRE_OCR_ZOOM` | 2 | Agrandissement des pages scannées avant OCR. Valeur retenue par le banc d'essai : 3 était moins bon |
| `METRE_ANALYSES_PARALLELES` | 2 | Analyses simultanées |
| `METRE_TAILLE_MAX_FICHIER_MO` | 200 | Taille maximale d'un plan |
| `METRE_FICHIERS_MAX_PAR_PROJET` | 500 | Nombre maximal de plans par projet |
| `METRE_CORS_ORIGINES` | localhost:5173 | Origines autorisées en développement |
| `METRE_FRONTEND_DIR` | `frontend/dist` | Interface compilée servie par FastAPI |

## Sécurité

- Mots de passe hachés avec bcrypt ; sessions par jeton JWT signé (HS256).
- Contrôle d'accès par entreprise sur chaque projet, document et analyse.
- Dépôts contrôlés : extension, signature réelle du fichier (PDF, PNG, JPEG, TIFF, BMP), taille, noms de
  fichiers nettoyés, aucun chemin hors du dossier de stockage.
- Fichiers servis uniquement après authentification. L'interface les récupère avec le jeton, il n'y a aucun lien
  public. En ligne, l'API répond par un lien signé Supabase valable 5 minutes, créé à chaque demande.

## Limites connues et suites

- **Un seul processus API.** Les analyses tournent dans le processus de l'API. Une analyse interrompue par un
  redémarrage est marquée « Erreur » avec le message « relancez-la » ; elle n'est pas relancée automatiquement. Pour plusieurs serveurs, il faudra passer à une file de tâches
  (Redis + RQ ou Celery) : seul `app/services/analyse.py` est à adapter.
- **Pas d'outils d'administration.** Il n'y a pas encore d'invitation de collègues dans une entreprise, de
  réinitialisation de mot de passe ni de rôles. Le modèle de données le permet déjà : `Utilisateur` est rattaché à
  `Entreprise`.
- **Pas de migrations.** Les tables sont créées au démarrage. Ajouter Alembic avant la première évolution du
  schéma en production.
- **Comptages indicatifs.** Les comptages de repères restent à vérifier par le métreur, comme dans la version
  bureau.
