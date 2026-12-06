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
