# MÉTRIXIA – Le métré intelligent, du plan au chiffrage

Version web de l'Agent IA de métré du gros œuvre, éditée par M2N Link Solutions.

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
| `backend/app/` | API FastAPI : `config`, `models`, `schemas`, `security`, `deps`, `erreurs`, `routers/`, `services/` |
| `backend/migrations/` | Migrations du schéma de la base (Alembic), appliquées au démarrage |
| `backend/tests/` | Tests de l'API (parcours complet, isolation entre entreprises, abonnements, sécurité, migrations) |
| `frontend/src/` | Interface : `pages/` (connexion, projets, projet, abonnement, `admin/`) et `components/` |
| `.github/workflows/` | Contrôles automatiques à chaque envoi sur GitHub |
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
`exemples/PLANS_TEST_VECTORIEL.pdf`, lancer l'analyse, puis dans « Métré assisté » cliquer sur « Reprendre les
semelles lues sur les plans ». Le résultat attendu est 14,04 m³ de béton de semelles (voir
`exemples/RESULTATS_ATTENDUS.txt`). Avec `exemples/PLANS_TEST_SCANNE.pdf`, les nombres sont proposés et il faut les
confirmer ligne par ligne (voir « Plans scannés » ci-dessous).

## Tests et contrôles

```bat
cd backend
set PYTHONUTF8=1
.venv\Scripts\ruff check . ..\api ..\outils
.venv\Scripts\python -m pytest -q
cd ..\frontend
npm run build
```

`ruff` analyse le code Python (règles dans `backend/ruff.toml`). `npm run build` fait d'abord la vérification des
types TypeScript, puis la compilation. Les mêmes contrôles tournent sur GitHub à chaque envoi sur `main` et à chaque
demande de fusion (`.github/workflows/controles.yml`).

## Base de données : migrations

Le schéma est décrit par `backend/app/models.py` et appliqué par les migrations Alembic de `backend/migrations/`,
**automatiquement au démarrage** de l'API (un verrou PostgreSQL évite que deux instances migrent en même temps).
Une base créée avant Alembic est reconnue et reprise sans rien recréer.

Pour faire évoluer le schéma, depuis `backend/` :

```bat
.venv\Scripts\alembic revision --autogenerate -m "description du changement"
```

Relire le fichier créé dans `migrations/versions/`, puis lancer les tests : `test_migrations.py` vérifie que les
migrations reproduisent exactement `models.py`.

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

## Plans scannés

Un plan scanné est lu par OCR (Tesseract), en trois étapes :

1. **Premier passage** sur la page entière, avec un agrandissement adapté à la taille des caractères.
2. **Relecture ciblée des repères** sur les plans de fondations (`relire_reperes`). Les traits du dessin sont
   effacés, les petits groupes de lettres de la taille d'un repère sont isolés, puis chacun est relu seul. Un seul
   appel Tesseract lit tous les groupes. Les confusions « 1 » lu « l », « I » ou « | » ne sont corrigées que dans
   ces groupes isolés.
3. **Filtre par le tableau des semelles.** Un repère lu sur le scan mais absent du tableau (S35, S64…) est une
   erreur de lecture : il est écarté du comptage et signalé dans l'avertissement de la page.

Un nombre compté sur un scan n'est **jamais pré-rempli** dans le métré. La ligne affiche « lu : 6 ? » et un bouton
« Confirmer ». Tant que le métreur n'a pas confirmé ou corrigé ce nombre, la ligne n'entre pas dans le calcul et le
total ne s'affiche pas. Les nombres lus sur un PDF vectoriel restent pré-remplis, comme avant.

Mesures sur ce PC (Tesseract 5.4), en repères de semelles retrouvés sur le plan :

| Plan | Avant | Après |
|---|---|---|
| Plan d'essai scanné (200 dpi) | 12/16 | 16/16 |
| LOT 35 scanné à 300 dpi | 11/18 | 16/18 |
| LOT 35 scanné à 200 dpi | 8/18, plus un faux repère | 15/18, sans faux repère |

Ces scans sont propres, fabriqués à partir des PDF. Un vrai scan (rotation, taches, tampons) reste à tester.

Description détaillée, mesures en ligne et limites : [docs/AMELIORATIONS_OCR.md](docs/AMELIORATIONS_OCR.md).

## Configuration

Variables d'environnement préfixées `METRE_` (ou fichier `backend/.env`) :

| Variable | Défaut | Rôle |
|---|---|---|
| `METRE_DATABASE_URL` | SQLite `backend/data/metre.db` | Ex. `postgresql+psycopg://user:mdp@hote:5432/metre` |
| `METRE_SECRET_KEY` | clé de développement | **Obligatoire en production**, 32 caractères minimum : sans elle, le serveur refuse de démarrer (sur Vercel ou avec PostgreSQL) |
| `METRE_STOCKAGE_DIR` | `backend/data/fichiers` | Dossier des plans déposés |
| `METRE_JETON_MINUTES` | 720 | Durée d'une session |
| `METRE_OCR_ZOOM` | 2 | Agrandissement des pages scannées avant OCR. Valeur retenue par le banc d'essai : 3 était moins bon |
| `METRE_ANALYSES_PARALLELES` | 2 | Analyses simultanées |
| `METRE_TAILLE_MAX_FICHIER_MO` | 200 | Taille maximale d'un plan |
| `METRE_FICHIERS_MAX_PAR_PROJET` | 500 | Nombre maximal de plans par projet |
| `METRE_CORS_ORIGINES` | localhost:5173 | Origines autorisées en développement |
| `METRE_FRONTEND_DIR` | `frontend/dist` | Interface compilée servie par FastAPI |
| `METRE_SMTP_HOTE` | vide | Serveur d'envoi des e-mails. Vide : « Mot de passe oublié » affiche un message d'attente |
| `METRE_SMTP_PORT` | 587 | 587 en STARTTLS, 465 avec `METRE_SMTP_SSL=true` |
| `METRE_SMTP_UTILISATEUR` / `METRE_SMTP_MOT_DE_PASSE` | vide | Identifiants du compte d'envoi |
| `METRE_EMAIL_EXPEDITEUR` | vide | Ex. `MÉTRIXIA <no-reply@votre-domaine.ma>`. Obligatoire avec `METRE_SMTP_HOTE` |
| `METRE_URL_PUBLIQUE` | adresse Vercel, sinon 1re origine CORS | Adresse du site, utilisée dans le lien envoyé |
| `METRE_REINITIALISATION_MINUTES` | 60 | Durée de validité du lien de réinitialisation |
| `METRE_ADMINS` | vide | Adresses e-mail des administrateurs, séparées par des virgules. Créer le compte **avant** de déclarer l'adresse : une adresse déclarée sans compte est réservée et refusée à l'inscription |
| `METRE_DOCS_API` | true (false sur Vercel) | Documentation interactive de l'API sur `/api/docs` |
| `METRE_CONTROLE_ABONNEMENTS` | true | `false` ouvre toutes les fonctions à tous les comptes (développement) |
| `METRE_ESSAI_JOURS` | 14 | Durée proposée pour un essai (modifiable à chaque validation) |

### Mot de passe oublié

Activé dès que `METRE_SMTP_HOTE` et `METRE_EMAIL_EXPEDITEUR` sont renseignés (sur Vercel : variables du projet,
puis redéploiement). `/api/sante` indique `email_disponible`.

- Le lien reçu ouvre `/reinitialiser`. Il expire après 60 minutes et ne sert qu'une fois : il porte une empreinte
  du mot de passe actuel, qui change dès qu'il est utilisé.
- Changer de mot de passe ferme les autres sessions ouvertes sur le compte.
- La réponse est la même, que l'adresse ait un compte ou non. Une seule demande par adresse et par minute
  (compteur en base, valable pour toutes les instances).
- L'adresse du site vient de la configuration, jamais de l'en-tête `Host` de la requête : un lien piégé ne peut
  pas être fabriqué en changeant cet en-tête.

### Mon compte

Page `/compte` (menu *Mon compte* de l'espace client, ou clic sur son nom) ; `/admin/compte` dans l'administration.

- **Mes informations** : nom et adresse e-mail. Changer d'adresse (l'identifiant de connexion) demande le mot de
  passe ; une adresse déjà utilisée ou réservée aux administrateurs est refusée. L'adresse d'un administrateur se
  change dans `METRE_ADMINS`, ses droits y étant attachés.
- **Mon entreprise** : raison sociale, ICE (15 chiffres), adresse, ville, téléphone, reprises sur les factures et
  visibles dans la fiche client de l'administration. Modifiables quel que soit l'état de l'abonnement.
- **Mot de passe** : l'actuel est demandé ; la session en cours reste ouverte (nouveau jeton), les autres sessions
  du compte sont fermées.
- Les erreurs de mot de passe sur cette page comptent dans la limite des tentatives de connexion.

## Deux espaces : administration et clients

Une seule page de connexion ; l'espace ouvert dépend du compte.

- **Clients** : *Projets*, *Abonnement* et *Mon compte*, sous l'en-tête bleu nuit.
- **Administrateurs** (`METRE_ADMINS`) : ils arrivent dans l'**administration de la plateforme** (`/admin`), avec sa
  barre latérale :
  - *Tableau de bord* : encaissements du mois, de l'année et des 12 derniers mois, revenu mensuel récurrent,
    clients par statut et par offre, inscriptions à valider, échéances sous 30 jours, derniers paiements,
    pages analysées ;
  - *Clients et abonnements* : validation, essais, activation, paiements, suspension.

  Le bouton **Espace client** ouvre leurs propres projets ; le bouton **Administration** de l'en-tête les ramène au
  back-office. Les routes `/api/admin/…` répondent 404 à tout autre compte.

## Abonnements

Phase 1 : facture et virement (ou chèque), activation par un administrateur. Pas de paiement en ligne.

1. **Inscription.** Le compte est créé « à valider ». Le client voit l'application et les offres, mais ne peut
   rien créer.
2. **Validation.** Dans *Administration › Clients et abonnements*, l'administrateur ouvre l'essai (14 jours par défaut, 3 projets,
   60 pages analysées par mois).
3. **Souscription.** Le client choisit une offre ; M2N Link Solutions lui envoie la facture. À réception du
   paiement, l'administrateur active l'offre (mensuelle ou annuelle) et enregistre le paiement : montant TTC,
   mode, date, n° de facture, référence. Un renouvellement prolonge la période à partir de sa date de fin.
4. **Échéance.** À la date de fin, l'abonnement passe « expiré ». L'administrateur peut aussi le suspendre, avec un
   motif affiché au client.

Un abonnement expiré, suspendu ou à valider **ne bloque jamais la consultation** : projets, métrés, DQE et
audits restent visibles. Sont refusés (réponse 402) : créer ou renommer un projet, déposer des plans, lancer une
analyse, modifier le métré ou les prix, exporter en Excel.

Limites de chaque offre :

- nombre de projets enregistrés en même temps ;
- pages de plans analysées par mois civil. Relancer une analyse recompte ses pages, et supprimer un projet ne
  rend pas les pages déjà consommées.

Les **prix et les limites** sont regroupés dans [backend/app/offres.py](backend/app/offres.py). Les prix actuels
sont des **exemples** à remplacer avant l'ouverture commerciale. Les administrateurs (`METRE_ADMINS`) ne sont
soumis à aucune limite.

## Sécurité

- Mots de passe hachés avec bcrypt ; sessions par jeton JWT signé (HS256). Le serveur refuse de démarrer en
  production avec la clé d'exemple ou une clé trop courte.
- **Tentatives de connexion limitées** : après 5 échecs en 15 minutes sur une adresse e-mail (ou 30 depuis une même
  machine), la connexion est refusée (429) jusqu'à la fin de la fenêtre. Compteur en base (table `tentatives`),
  valable pour toutes les instances Vercel.
- **Administrateurs** : droits accordés par `METRE_ADMINS`. L'inscription publique refuse une adresse déclarée
  administrateur, l'adresse e-mail n'étant pas vérifiée à l'inscription.
- En-têtes de sécurité sur toutes les réponses (`X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`) et
  politique de contenu (`Content-Security-Policy`) sur l'interface, dans `vercel.json`, `nginx.conf` et l'API.
- Documentation de l'API (`/api/docs`) masquée en production.
- Erreurs de saisie renvoyées en français (`app/erreurs.py`).
- Contrôle d'accès par entreprise sur chaque projet, document et analyse.
- Dépôts contrôlés : extension, signature réelle du fichier (PDF, PNG, JPEG, TIFF, BMP), taille, noms de
  fichiers nettoyés, aucun chemin hors du dossier de stockage.
- Fichiers servis uniquement après authentification. L'interface les récupère avec le jeton, il n'y a aucun lien
  public. En ligne, l'API répond par un lien signé Supabase valable 5 minutes, créé à chaque demande.

## Limites connues et suites

- **Un seul processus API.** Les analyses tournent dans le processus de l'API. Une analyse interrompue par un
  redémarrage est marquée « Erreur » avec le message « relancez-la » ; elle n'est pas relancée automatiquement. Pour plusieurs serveurs, il faudra passer à une file de tâches
  (Redis + RQ ou Celery) : seul `app/services/analyse.py` est à adapter.
- **Un utilisateur par entreprise.** Pas encore d'invitation de collègues ni de rôles dans une entreprise. Le
  modèle de données le permet déjà : `Utilisateur` est rattaché à `Entreprise`.
- **Adresse e-mail non vérifiée à l'inscription.** À ajouter avec l'envoi d'e-mails (lien de confirmation).
- **Comptages indicatifs.** Les comptages de repères restent à vérifier par le métreur, comme dans la version
  bureau. Sur un scan, ils doivent en plus être confirmés ligne par ligne. Un repère posé sur des hachures est
  souvent manqué.
