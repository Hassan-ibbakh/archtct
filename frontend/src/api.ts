// Accès à l'API FastAPI. Le jeton de connexion est gardé dans le navigateur (localStorage).

const CLE_JETON = 'metre.jeton'

export const jeton = {
  lire: () => localStorage.getItem(CLE_JETON),
  ecrire: (v: string) => localStorage.setItem(CLE_JETON, v),
  effacer: () => localStorage.removeItem(CLE_JETON),
}

export class ErreurApi extends Error {
  constructor(message: string, public statut: number) {
    super(message)
  }
}

function messageErreur(corps: unknown, statut: number): string {
  const detail = (corps as { detail?: unknown })?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length) {
    // Erreurs de validation Pydantic : [{loc, msg}]
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join('.') || 'champ'} : ${d.msg ?? ''}`)
      .join(' ; ')
  }
  return `Erreur ${statut}`
}

let surSessionExpiree: () => void = () => {}
export function quandSessionExpiree(f: () => void) {
  surSessionExpiree = f
}

async function requete(chemin: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers)
  const j = jeton.lire()
  if (j) headers.set('Authorization', `Bearer ${j}`)
  const rep = await fetch(`/api${chemin}`, { ...init, headers })
  if (!rep.ok) {
    let corps: unknown = null
    try {
      corps = await rep.json()
    } catch {
      /* réponse sans JSON */
    }
    if (rep.status === 401 && j) surSessionExpiree()
    throw new ErreurApi(messageErreur(corps, rep.status), rep.status)
  }
  return rep
}

export async function get<T>(chemin: string): Promise<T> {
  return (await requete(chemin)).json() as Promise<T>
}

export async function envoyer<T>(methode: 'POST' | 'PUT' | 'PATCH' | 'DELETE', chemin: string, corps?: unknown): Promise<T> {
  const rep = await requete(chemin, {
    method: methode,
    headers: corps === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: corps === undefined ? undefined : JSON.stringify(corps),
  })
  return (rep.status === 204 ? null : await rep.json()) as T
}

export async function deposerFichiers<T>(chemin: string, fichiers: File[]): Promise<T> {
  const form = new FormData()
  fichiers.forEach((f) => form.append('fichiers', f))
  return (await requete(chemin, { method: 'POST', body: form })).json() as Promise<T>
}

/**
 * Dépôt direct navigateur → Supabase Storage (pas de limite de taille de l'hébergeur de l'API) :
 * 1. l'API réserve un chemin et renvoie un lien signé ; 2. le fichier est envoyé à ce lien ;
 * 3. l'API contrôle le fichier (format, taille, pages) et l'enregistre dans le projet.
 */
export interface Progression {
  etape: 'envoi' | 'controle'
  envoye: number // octets
  total: number
  debit: number // octets par seconde
}

export async function televerserDirect<T>(
  projetId: number,
  fichier: File,
  surProgression: (p: Progression) => void = () => {},
): Promise<T> {
  const { chemin, url } = await envoyer<{ chemin: string; url: string }>(
    'POST', `/projets/${projetId}/documents/televersements`, { nom: fichier.name, taille: fichier.size })
  await envoyerAvecProgression(url, fichier, surProgression)
  surProgression({ etape: 'controle', envoye: fichier.size, total: fichier.size, debit: 0 })
  return envoyer<T>('POST', `/projets/${projetId}/documents/confirmer`, { chemin })
}

/** PUT vers le lien signé ; XMLHttpRequest car fetch ne donne pas la progression d'un envoi. */
function envoyerAvecProgression(url: string, fichier: File, surProgression: (p: Progression) => void): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    const debut = performance.now()
    xhr.open('PUT', url)
    xhr.setRequestHeader('Content-Type', fichier.type || 'application/octet-stream')
    xhr.setRequestHeader('x-upsert', 'false')
    xhr.upload.onprogress = (e) => {
      const secondes = (performance.now() - debut) / 1000
      surProgression({ etape: 'envoi', envoye: e.loaded, total: e.total || fichier.size, debit: secondes > 0 ? e.loaded / secondes : 0 })
    }
    xhr.onload = () =>
      xhr.status < 300
        ? resolve()
        : reject(new ErreurApi(`« ${fichier.name} » : envoi vers le stockage refusé (${xhr.status}).`, xhr.status))
    xhr.onerror = () => reject(new ErreurApi(`« ${fichier.name} » : connexion interrompue pendant l'envoi.`, 0))
    xhr.send(fichier)
  })
}

/** Télécharge un fichier protégé (Excel) : fetch avec le jeton puis lien temporaire. */
export async function telecharger(chemin: string, nomParDefaut: string) {
  const rep = await requete(chemin)
  const dispo = rep.headers.get('Content-Disposition') ?? ''
  const nom = decodeURIComponent(/filename\*=utf-8''([^;]+)/i.exec(dispo)?.[1] ?? /filename="?([^";]+)/i.exec(dispo)?.[1] ?? nomParDefaut)
  const url = URL.createObjectURL(await rep.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = nom
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}

/** Image protégée (page de plan) : renvoie une URL locale à libérer avec URL.revokeObjectURL. */
export async function imageProtegee(chemin: string): Promise<string> {
  return URL.createObjectURL(await (await requete(chemin)).blob())
}
