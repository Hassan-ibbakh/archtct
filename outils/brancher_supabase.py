"""Branche Supabase : vérifie la base et le stockage, crée les tables, puis enregistre les variables dans Vercel.

Usage (depuis la racine du projet) :
    backend\\.venv\\Scripts\\python outils\\brancher_supabase.py            vérifications seulement
    backend\\.venv\\Scripts\\python outils\\brancher_supabase.py --vercel   + variables Vercel (production)

Lit le fichier .env.supabase (jamais versionné). Les secrets ne sont jamais affichés.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote, urlsplit

RACINE = Path(__file__).resolve().parent.parent
FICHIER = RACINE / '.env.supabase'


def lire_fichier() -> dict[str, str]:
    if not FICHIER.is_file():
        sys.exit(f'Fichier absent : {FICHIER}')
    valeurs = {}
    for ligne in FICHIER.read_text(encoding='utf-8').splitlines():
        ligne = ligne.strip()
        if ligne and not ligne.startswith('#') and '=' in ligne:
            k, v = ligne.split('=', 1)
            valeurs[k.strip()] = v.strip().strip('"').strip("'")
    return valeurs


def url_base(v: dict[str, str]) -> str:
    url = v.get('SUPABASE_DB_URL', '')
    mdp = v.get('SUPABASE_DB_MOT_DE_PASSE', '')
    if not url:
        sys.exit('SUPABASE_DB_URL est vide.')
    # Adresse reconstruite : schéma://utilisateur:<mot de passe encodé>@hôte:port/base.
    # Le mot de passe vient de SUPABASE_DB_MOT_DE_PASSE (caractères spéciaux encodés) ; à défaut,
    # celui écrit dans l'adresse, sans les crochets du modèle [YOUR-PASSWORD].
    m = re.fullmatch(r'(?:postgres(?:ql)?(?:\+psycopg)?)://([^:/@]+):(.*)@([^@]+)', url)
    if not m:
        sys.exit('SUPABASE_DB_URL : format attendu postgresql://utilisateur:motdepasse@hôte:6543/postgres')
    utilisateur, mdp_url, hote = m.groups()
    if not mdp:
        mdp = mdp_url[1:-1] if mdp_url.startswith('[') and mdp_url.endswith(']') else mdp_url
    if not mdp or mdp == 'YOUR-PASSWORD':
        sys.exit('Renseignez SUPABASE_DB_MOT_DE_PASSE.')
    url = f'postgresql+psycopg://{utilisateur}:{quote(mdp, safe="")}@{hote}'
    port = urlsplit(url).port
    if port != 6543:
        print(f'  ! Port {port} : pour Vercel, utilisez le « Transaction pooler » (port 6543). '
              'La connexion directe (5432) est en IPv6 seulement et échoue depuis Vercel.')
    return url


def etape(titre: str):
    print(f'\n▸ {titre}')


def main() -> None:
    v = lire_fichier()
    url_db = url_base(v)
    supa_url = v.get('SUPABASE_URL', '').rstrip('/')
    cle = v.get('SUPABASE_CLE_SECRETE', '')
    if not supa_url.startswith('https://') or not cle:
        sys.exit('SUPABASE_URL (https://….supabase.co) et SUPABASE_CLE_SECRETE sont obligatoires.')

    # Configuration de l'API avant son import.
    os.environ.update({'METRE_DATABASE_URL': url_db, 'METRE_SUPABASE_URL': supa_url,
                       'METRE_SUPABASE_CLE_SERVICE': cle, 'VERCEL': '1',
                       'METRE_STOCKAGE_DIR': tempfile.mkdtemp(prefix='supabase_test_')})
    sys.path.insert(0, str(RACINE / 'backend'))
    import httpx
    from sqlalchemy import inspect, text

    from app import stockage_distant as sd
    from app.database import engine, preparer_base

    etape('Base de données PostgreSQL')
    with engine.connect() as c:
        version = c.execute(text('select version()')).scalar()
    print('  ✔ connexion :', version.split(',')[0])
    preparer_base()
    tables = sorted(inspect(engine).get_table_names())
    print('  ✔ tables :', ', '.join(tables))
    with engine.connect() as c:
        rls = c.execute(text("select relname from pg_class where relrowsecurity and relname = any(:t)"),
                        {'t': tables}).scalars().all()
    print(f'  ✔ RLS active sur {len(rls)}/{len(tables)} tables (API REST publique de Supabase bloquée)')

    etape('Supabase Storage')
    sd.creer_bucket()
    print(f'  ✔ bucket privé « {sd.get_settings().supabase_bucket} »')
    essai = 'essais/connexion é.pdf'
    contenu = b'%PDF-1.4 essai de connexion'
    p = Path(os.environ['METRE_STOCKAGE_DIR']) / 'essai.pdf'
    p.write_bytes(contenu)
    sd.envoyer(essai, p)
    print('  ✔ envoi depuis le serveur')
    retour = Path(os.environ['METRE_STOCKAGE_DIR']) / 'retour.pdf'
    sd.telecharger(essai, retour)
    assert retour.read_bytes() == contenu
    print('  ✔ lecture depuis le serveur')
    direct = 'essais/depot direct.pdf'
    rep = httpx.put(sd.url_televersement(direct), content=contenu,
                    headers={'Content-Type': 'application/pdf', 'x-upsert': 'false'}, timeout=30)
    rep.raise_for_status()
    print('  ✔ dépôt direct par lien signé (chemin utilisé par le navigateur)')
    assert httpx.get(sd.url_lecture(essai), timeout=30).content == contenu
    print('  ✔ lien de lecture signé')
    publique = httpx.get(f'{supa_url}/storage/v1/object/public/{sd.get_settings().supabase_bucket}/{sd.cle_distante(essai)}',
                         timeout=30)
    print('  ✔ bucket non public (accès anonyme refusé)' if publique.status_code >= 400
          else '  ✘ ATTENTION : le fichier est lisible sans authentification !')
    sd.supprimer(sd.lister('essais'))
    print('  ✔ suppression')

    if '--vercel' in sys.argv:
        etape('Variables Vercel (production)')
        import shutil
        vercel = shutil.which('vercel') or str(Path(os.environ.get('APPDATA', '')) / 'npm' / 'vercel.cmd')
        for nom, valeur in (('METRE_DATABASE_URL', url_db), ('METRE_SUPABASE_URL', supa_url),
                            ('METRE_SUPABASE_CLE_SERVICE', cle)):
            subprocess.run([vercel, 'env', 'rm', nom, 'production', '--yes'], cwd=RACINE,
                           capture_output=True, text=True)
            r = subprocess.run([vercel, 'env', 'add', nom, 'production'], cwd=RACINE, input=valeur,
                               capture_output=True, text=True)
            print(f"  {'✔' if r.returncode == 0 else '✘'} {nom}" + ('' if r.returncode == 0 else f' : {r.stderr.strip()[-200:]}'))
        print('\nRedéployez ensuite : vercel deploy --prod')
    print('\nSupabase est prêt.')


if __name__ == '__main__':
    main()
