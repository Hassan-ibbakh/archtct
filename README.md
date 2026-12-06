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

## Vercel (démonstration) puis Supabase

En ligne : https://agent-metre-gros-oeuvre.vercel.app

- **Interface** : fichiers statiques compilés depuis `frontend/dist`.
- **API** : fonction Python `api/index.py`. Les dépendances sont dans le `requirements.txt` à la racine.
- **Configuration** : `vercel.json`. Déploiement avec `vercel deploy --prod`.
- **Clé de session** : variable `METRE_SECRET_KEY`, définie dans le projet Vercel.

Limites actuelles sur Vercel :

- **Données temporaires.** Tant que la base n'est pas branchée, la base et les plans sont dans `/tmp`. Ils sont
  effacés quand l'instance s'arrête.
- **Pas d'OCR.** Tesseract n'existe pas sur Vercel : les plans scannés ne sont pas lus. Les PDF vectoriels sont
  lus normalement.
- **Taille et durée.** Un plan fait au maximum 4 Mo (limite des requêtes Vercel : 4,5 Mo). L'analyse se fait
  pendant la requête et ne peut pas dépasser 300 s.

Brancher Supabase :

1. **Base de données.** Dans Vercel, définir `METRE_DATABASE_URL` avec la chaîne de connexion du pooler
   Supabase (port 6543), au format `postgresql+psycopg://postgres.<ref>:<mot de passe>@<hôte>.pooler.supabase.com:6543/postgres`.
   Les tables sont créées au premier appel. `app/database.py` est déjà adapté au serverless : pas de pool gardé
   entre deux requêtes, requêtes préparées désactivées.
2. **Fichiers.** Les plans déposés doivent aller dans Supabase Storage au lieu de `/tmp`. C'est à faire : seul
   `app/storage.py` est à adapter.
3. **OCR des plans scannés.** Il demande un serveur qui a Tesseract : l'image Docker de `backend/`, sur Render,
   Railway ou un VPS.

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
  public.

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
