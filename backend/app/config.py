"""Configuration de l'API (variables d'environnement préfixées METRE_, ou fichier backend/.env)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / 'data'
SECRET_DEV = 'dev-uniquement-a-changer-en-production'
# Valeurs d'exemple (code, .env.example) : jamais acceptées en production.
SECRETS_EXEMPLE = {SECRET_DEV, 'remplacer-par-une-cle-aleatoire-de-48-caracteres-minimum'}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / '.env', env_prefix='METRE_', extra='ignore')

    # Base de données : SQLite en développement, PostgreSQL en production
    # (ex. postgresql+psycopg://metre:motdepasse@db:5432/metre).
    database_url: str = f"sqlite:///{(DATA_DIR / 'metre.db').as_posix()}"
    # Dossier des plans déposés par les utilisateurs.
    stockage_dir: Path = DATA_DIR / 'fichiers'

    secret_key: str = SECRET_DEV
    jeton_minutes: int = 12 * 60

    # Lecture des plans : rendu OCR x2 = meilleur résultat mesuré par le benchmark
    # (BENCHMARK_ET_PROPOSITIONS.txt de la V14 : 100 % des tableaux scannés, 96 % des repères).
    ocr_zoom: float = 2.0
    analyses_paralleles: int = 2
    # Tests : exécuter l'analyse dans la requête au lieu d'une tâche de fond.
    analyse_synchrone: bool = False

    taille_max_fichier_mo: int = 200
    fichiers_max_par_projet: int = 500
    cors_origines: list[str] = ['http://localhost:5173', 'http://127.0.0.1:5173']

    # Supabase Storage (optionnel) : copie de référence des plans, dépôt direct depuis le navigateur.
    # La clé « service_role » ne doit jamais quitter le serveur.
    supabase_url: str = ''
    supabase_cle_service: str = ''
    supabase_bucket: str = 'plans'
    taille_max_televersement_mo: int = 50          # dépôt direct (limite du plan gratuit Supabase : 50 Mo)
    # Une analyse « en cours » plus ancienne est considérée comme interrompue (serveur arrêté, délai dépassé).
    analyse_duree_max_s: int = 1800

    # Envoi des e-mails (réinitialisation du mot de passe) par SMTP : Brevo, Resend, messagerie du domaine…
    # Hôte vide = fonction désactivée (l'interface affiche alors un message d'attente).
    smtp_hote: str = ''
    smtp_port: int = 587
    smtp_utilisateur: str = ''
    smtp_mot_de_passe: str = ''
    smtp_ssl: bool = False                 # True : SSL direct (port 465) ; False : STARTTLS (port 587)
    email_expediteur: str = ''             # ex. « MÉTRIXIA <no-reply@m2nlinksolutions.com> »
    # Adresse publique de l'interface, utilisée dans les liens envoyés par e-mail. Jamais déduite de la
    # requête (en-tête Host falsifiable) ; en développement, la première origine CORS est utilisée.
    url_publique: str = ''
    reinitialisation_minutes: int = 60

    # Abonnements. Désactiver le contrôle (développement, tests) ouvre toutes les fonctions à tous les comptes.
    controle_abonnements: bool = True
    # Administrateurs MÉTRIXIA : adresses e-mail de comptes existants, séparées par des virgules.
    # Ils accèdent à l'espace d'administration et ne sont soumis à aucune limite.
    admins: str = ''
    essai_jours: int = 14

    # Documentation interactive de l'API (/api/docs) : utile en développement, masquée en production
    # (elle listerait les routes d'administration).
    docs_api: bool = True

    def en_production(self) -> bool:
        return bool(os.environ.get('VERCEL')) or not self.database_url.startswith('sqlite')

    def cle_secrete_faible(self) -> bool:
        return self.secret_key in SECRETS_EXEMPLE or len(self.secret_key) < 32

    def est_admin(self, email: str) -> bool:
        return email.strip().lower() in {a.strip().lower() for a in self.admins.split(',') if a.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
