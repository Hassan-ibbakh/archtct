const nf = (min: number, max: number) => new Intl.NumberFormat('fr-FR', { minimumFractionDigits: min, maximumFractionDigits: max })
const f3 = nf(0, 3)
const f2 = nf(2, 2)

export const quantite = (v: number | null | undefined) => (v == null ? '—' : f3.format(v))
export const dh = (v: number | null | undefined) => (v == null ? '—' : `${f2.format(v)} DH`)
export const date = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' }) : '—'
export const taille = (octets: number) =>
  octets < 1024 * 1024 ? `${Math.max(1, Math.round(octets / 1024))} Ko` : `${(octets / 1024 / 1024).toFixed(1)} Mo`

export const LIBELLES_STATUT: Record<string, string> = {
  en_attente: 'En attente',
  en_cours: 'En cours',
  terminee: 'Terminée',
  erreur: 'Erreur',
  annulee: 'Annulée',
}
export const jour = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleDateString('fr-FR', { day: '2-digit', month: 'short', year: 'numeric' }) : '—'
export const entier = (v: number) => new Intl.NumberFormat('fr-FR').format(v)
export const initiales = (nom: string) =>
  nom.trim().split(/\s+/).slice(0, 2).map((m) => m[0]?.toUpperCase() ?? '').join('') || '?'
/** « 2026-12 » → « déc. » (court) ou « décembre 2026 » (long). */
export const nomMois = (aaaaMm: string, long = false) =>
  new Date(`${aaaaMm}-15T12:00:00`).toLocaleDateString('fr-FR', long ? { month: 'long', year: 'numeric' } : { month: 'short' })
