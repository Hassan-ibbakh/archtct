import { useQuery } from '@tanstack/react-query'
import { Link, useLocation } from 'react-router-dom'
import { get } from './api'
import { entier, jour } from './format'
import { Attention, Info } from './components/Icones'
import type { MonAbonnement, Offre, StatutAbonnement } from './types'

export const LIBELLES_ABONNEMENT: Record<StatutAbonnement, string> = {
  en_attente: 'À valider',
  essai: 'Essai',
  actif: 'Actif',
  expire: 'Expiré',
  suspendu: 'Suspendu',
}

export const MODES_PAIEMENT: Record<string, string> = {
  virement: 'Virement', cheque: 'Chèque', especes: 'Espèces', carte: 'Carte', autre: 'Autre',
}

export const useAbonnement = () =>
  useQuery({ queryKey: ['abonnement'], queryFn: () => get<MonAbonnement>('/abonnement'), staleTime: 30_000 })

export function BadgeAbonnement({ statut }: { statut: StatutAbonnement }) {
  return <span className={`badge badge-ab-${statut}`}>{LIBELLES_ABONNEMENT[statut]}</span>
}

/** Bandeau sous l'en-tête : compte à valider, essai, échéance proche, expiration ou suspension. */
export function BandeauAbonnement() {
  const ab = useAbonnement()
  const { pathname } = useLocation()
  const d = ab.data
  // La page « Mon abonnement » affiche déjà ces informations.
  if (!d?.controle || pathname === '/abonnement') return null
  const e = d.etat
  const proche = e.acces && e.jours_restants != null && e.jours_restants <= 7
  if (e.statut === 'actif' && !proche) return null
  const bloque = !e.acces
  let texte: string
  if (e.statut === 'essai') texte = `Période d'essai : ${e.jours_restants} jour${(e.jours_restants ?? 0) > 1 ? 's' : ''} restant${(e.jours_restants ?? 0) > 1 ? 's' : ''}, jusqu'au ${jour(e.fin)}.`
  else if (proche) texte = `Votre abonnement ${e.nom_offre} se termine le ${jour(e.fin)} (dans ${e.jours_restants} jour${(e.jours_restants ?? 0) > 1 ? 's' : ''}).`
  else texte = e.message + (e.motif_suspension ? ` Motif : ${e.motif_suspension}` : '')
  return (
    <div className={`bandeau-abonnement ${bloque ? 'bloque' : ''}`} role="status">
      <div className="bandeau-abonnement-interieur">
        {bloque ? <Attention taille={18} /> : <Info taille={18} />}
        <span>{texte}</span>
        <Link to="/abonnement">{e.statut === 'en_attente' ? 'Découvrir les offres' : bloque ? 'Renouveler' : 'Voir les offres'}</Link>
      </div>
    </div>
  )
}

/** Jauge de consommation : valeur / maximum (maximum nul = illimité). */
export function Jauge({ libelle, valeur, max, unite }: { libelle: string; valeur: number; max: number | null; unite: string }) {
  const pct = max ? Math.min(100, Math.round((100 * valeur) / max)) : 0
  const niveau = pct >= 100 ? 'plein' : pct >= 80 ? 'haut' : ''
  return (
    <div className="jauge">
      <div className="jauge-ligne">
        <span>{libelle}</span>
        <strong>{entier(valeur)} {max != null ? `/ ${entier(max)}` : ''} <small>{unite}{max == null ? ' — illimité' : ''}</small></strong>
      </div>
      <div className={`jauge-barre ${niveau}`}><div style={{ width: max ? `${pct}%` : '0%' }} /></div>
    </div>
  )
}

export const libelleLimites = (o: Offre) => [
  o.projets_max == null ? 'Projets illimités' : `${o.projets_max} projets enregistrés`,
  `${entier(o.pages_par_mois)} pages de plans analysées par mois`,
]
