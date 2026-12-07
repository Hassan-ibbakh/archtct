"""Envoi des e-mails par SMTP (bibliothèque standard, aucun service imposé)."""
from __future__ import annotations

import html
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, parseaddr

from app.config import get_settings

log = logging.getLogger(__name__)
DELAI_S = 20


class ErreurEnvoi(RuntimeError):
    pass


def actif() -> bool:
    s = get_settings()
    return bool(s.smtp_hote and s.email_expediteur)


def url_publique() -> str:
    s = get_settings()
    return (s.url_publique or (s.cors_origines[0] if s.cors_origines else 'http://localhost:5173')).rstrip('/')


def envoyer(destinataire: str, sujet: str, texte: str, html_: str) -> None:
    s = get_settings()
    nom, adresse = parseaddr(s.email_expediteur)
    msg = EmailMessage()
    msg['From'] = formataddr((nom or 'MÉTRIXIA', adresse))
    msg['To'] = destinataire
    msg['Subject'] = sujet
    msg['Message-ID'] = make_msgid(domain=adresse.rsplit('@', 1)[-1] if '@' in adresse else None)
    msg.set_content(texte)
    msg.add_alternative(html_, subtype='html')
    contexte = ssl.create_default_context()
    try:
        if s.smtp_ssl:
            serveur = smtplib.SMTP_SSL(s.smtp_hote, s.smtp_port, timeout=DELAI_S, context=contexte)
        else:
            serveur = smtplib.SMTP(s.smtp_hote, s.smtp_port, timeout=DELAI_S)
        with serveur:
            if not s.smtp_ssl:
                serveur.starttls(context=contexte)
            if s.smtp_utilisateur:
                serveur.login(s.smtp_utilisateur, s.smtp_mot_de_passe)
            serveur.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:
        # Ni l'adresse du destinataire ni les identifiants dans le journal.
        log.error('Envoi d\'e-mail impossible (%s) : %s', type(exc).__name__, str(exc)[:200])
        raise ErreurEnvoi(str(exc)) from exc


def message_reinitialisation(nom: str, lien: str, minutes: int) -> tuple[str, str, str]:
    """(sujet, texte, html) de l'e-mail de réinitialisation."""
    sujet = 'MÉTRIXIA : réinitialisation de votre mot de passe'
    texte = (
        f'Bonjour {nom},\n\n'
        'Vous avez demandé à réinitialiser votre mot de passe MÉTRIXIA. Ouvrez ce lien pour en choisir un nouveau :\n\n'
        f'{lien}\n\n'
        f'Ce lien est valable {minutes} minutes et ne fonctionne qu\'une fois.\n'
        'Si vous n\'êtes pas à l\'origine de cette demande, ignorez cet e-mail : votre mot de passe ne change pas.\n\n'
        'MÉTRIXIA, M2N Link Solutions\nhttps://www.m2nlinksolutions.com/\n'
    )
    n, l = html.escape(nom), html.escape(lien, quote=True)
    html_ = f"""<!doctype html><html lang="fr"><body style="margin:0;background:#f4f6f9;font-family:Segoe UI,Arial,sans-serif;color:#1c2430">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:32px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:10px;overflow:hidden">
<tr><td style="background:#062a4a;padding:22px 28px;font-size:24px;font-weight:700;letter-spacing:1px;color:#ffffff">MÉTRIX<span style="color:#e0803a">IA</span></td></tr>
<tr><td style="padding:28px;font-size:16px;line-height:1.55">
<p style="margin:0 0 14px">Bonjour {n},</p>
<p style="margin:0 0 22px">Vous avez demandé à réinitialiser votre mot de passe MÉTRIXIA. Cliquez sur le bouton pour en choisir un nouveau.</p>
<p style="margin:0 0 22px"><a href="{l}" style="display:inline-block;background:#c4662d;color:#ffffff;text-decoration:none;font-weight:700;padding:13px 24px;border-radius:8px">Choisir un nouveau mot de passe</a></p>
<p style="margin:0 0 14px;font-size:14px;color:#44505f">Ce lien est valable {minutes} minutes et ne fonctionne qu'une fois. Si le bouton ne s'ouvre pas, copiez cette adresse dans votre navigateur :<br><a href="{l}" style="color:#0e3a63;word-break:break-all">{l}</a></p>
<p style="margin:0;font-size:14px;color:#44505f">Si vous n'êtes pas à l'origine de cette demande, ignorez cet e-mail : votre mot de passe ne change pas.</p>
</td></tr>
<tr><td style="padding:16px 28px;border-top:1px solid #dde3ea;font-size:13px;color:#627085">MÉTRIXIA, <a href="https://www.m2nlinksolutions.com/" style="color:#0e3a63">M2N Link Solutions</a></td></tr>
</table></td></tr></table></body></html>"""
    return sujet, texte, html_
