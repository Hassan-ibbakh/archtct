import { useState } from 'react'
import { BadgeAbonnement, Jauge, libelleLimites, MODES_PAIEMENT, useAbonnement } from '../abonnement'
import { dh, entier, jour } from '../format'
import { Calendrier, Coche, Etiquette, FichierExcel, Fleche, Tableau } from '../components/Icones'
import { Chargement, EnTeteSection } from '../components/Ui'
import type { Offre } from '../types'

const ETAPES = [
  { titre: 'Choisissez votre offre', texte: 'Mensuelle ou annuelle, selon votre volume de plans.' },
  { titre: 'Recevez votre facture', texte: 'Établie au nom de votre entreprise, avec votre ICE.' },
  { titre: 'Réglez par virement ou chèque', texte: 'En indiquant le numéro de facture en référence.' },
  { titre: 'Votre accès est activé', texte: "Dès réception du paiement, pour la période choisie." },
]

/** Page « Mon abonnement » : état, consommation du mois, offres, souscription, paiements. */
export default function AbonnementPage() {
  const ab = useAbonnement()
  const [periodicite, setPeriodicite] = useState<'mensuel' | 'annuel'>('mensuel')
  if (ab.isLoading) return <Chargement texte="Chargement de votre abonnement…" />
  if (ab.error || !ab.data) return <div className="alerte alerte-erreur">{(ab.error as Error)?.message}</div>
  const { etat: e, offres, tva, paiements, controle } = ab.data

  return (
    <div className="pile large">
      <section className="bandeau bandeau-compact">
        <div className="bandeau-texte">
          <span className="surtitre">Mon abonnement</span>
          <h1>{e.statut === 'essai' ? "Période d'essai" : e.nom_offre ? `Offre ${e.nom_offre}` : 'Aucune offre active'}{' '}
            {e.statut !== 'essai' && <BadgeAbonnement statut={e.statut} />}</h1>
          <p>
            {e.statut === 'en_attente' && e.message}
            {e.acces && e.fin && <>Valable jusqu'au <strong>{jour(e.fin)}</strong> — {e.jours_restants} jour{(e.jours_restants ?? 0) > 1 ? 's' : ''} restant{(e.jours_restants ?? 0) > 1 ? 's' : ''}{e.periodicite && ` · formule ${e.periodicite}le`}.</>}
            {(e.statut === 'expire' || e.statut === 'suspendu') && e.message}
            {e.motif_suspension && <> Motif : {e.motif_suspension}</>}
          </p>
          {!controle && <p className="muted-clair">Compte administrateur : aucune limite ne s'applique.</p>}
        </div>
        {e.acces && (
          <div className="bandeau-jauges">
            <Jauge libelle="Pages analysées ce mois" valeur={e.pages_mois} max={e.pages_max} unite="pages" />
            <Jauge libelle="Projets enregistrés" valeur={e.projets} max={e.projets_max} unite="projets" />
          </div>
        )}
      </section>

      <div className="entete-liste">
        <h2>Nos offres</h2>
        <div className="choix-periode" role="radiogroup" aria-label="Périodicité">
          {(['mensuel', 'annuel'] as const).map((p) => (
            <button key={p} role="radio" aria-checked={periodicite === p} className={periodicite === p ? 'actif' : ''}
              onClick={() => setPeriodicite(p)}>
              {p === 'mensuel' ? 'Mensuel' : 'Annuel'}
            </button>
          ))}
        </div>
      </div>
      <div className="grille-offres">
        {offres.map((o) => <CarteOffre key={o.code} o={o} periodicite={periodicite} tva={tva} actuelle={e.acces && e.offre === o.code} />)}
      </div>
      <p className="muted petit">Prix hors taxes, en dirhams ; TVA {Math.round(tva * 100)} % en sus. Toutes les offres comprennent la lecture des plans
        vectoriels et scannés, le métré assisté, le DQE, l'audit BET et l'export Excel.</p>

      <div className="carte">
        <EnTeteSection icone={<Etiquette />} titre="Comment souscrire ou renouveler"
          sousTitre="Contactez-nous en précisant l'offre et la périodicité choisies.">
          <a className="btn btn-orange" href="https://www.m2nlinksolutions.com/" target="_blank" rel="noopener noreferrer">
            Contacter M2N Link Solutions<Fleche taille={18} />
          </a>
        </EnTeteSection>
        <ol className="etapes-souscription">
          {ETAPES.map((s, i) => <li key={s.titre}><span className="numero">{i + 1}</span><strong>{s.titre}</strong><small>{s.texte}</small></li>)}
        </ol>
      </div>

      <div className="carte">
        <EnTeteSection icone={<Tableau />} titre="Mes paiements" sousTitre="Paiements reçus et périodes réglées." />
        {paiements.length === 0 ? <p className="muted">Aucun paiement enregistré pour l'instant.</p> : (
          <div className="defilement">
            <table className="tableau">
              <thead><tr><th>Date</th><th>Offre</th><th>Période</th><th className="num">Montant TTC</th><th>Mode</th><th>Facture</th></tr></thead>
              <tbody>
                {paiements.map((p) => (
                  <tr key={p.id}>
                    <td>{jour(p.date_paiement)}</td>
                    <td>{p.nom_offre} <small className="muted">({p.periodicite})</small></td>
                    <td><span className="avec-icone"><Calendrier taille={16} />{jour(p.periode_debut)} → {jour(p.periode_fin)}</span></td>
                    <td className="num"><strong>{dh(p.montant_ttc)}</strong></td>
                    <td>{MODES_PAIEMENT[p.mode] ?? p.mode}</td>
                    <td>{p.numero_facture || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

function CarteOffre({ o, periodicite, tva, actuelle }: { o: Offre; periodicite: 'mensuel' | 'annuel'; tva: number; actuelle: boolean }) {
  const prix = periodicite === 'annuel' ? o.prix_annuel_ht : o.prix_mensuel_ht
  const moisOfferts = o.prix_mensuel_ht && o.prix_annuel_ht ? Math.round(12 - o.prix_annuel_ht / o.prix_mensuel_ht) : 0
  return (
    <article className={`carte-offre ${actuelle ? 'actuelle' : ''}`}>
      {actuelle && <span className="ruban">Votre offre</span>}
      <span className="surtitre">{o.public}</span>
      <h3>{o.nom}</h3>
      <p className="muted">{o.description}</p>
      <div className="prix">
        <strong>{prix == null ? '—' : entier(prix)}</strong>
        <span>DH HT / {periodicite === 'annuel' ? 'an' : 'mois'}</span>
      </div>
      <small className="muted">
        soit {dh(prix == null ? null : prix * (1 + tva))} TTC
        {periodicite === 'annuel' && moisOfferts > 0 && <> · <span className="texte-orange">{moisOfferts} mois offerts</span></>}
      </small>
      <ul className="liste-coches">
        {libelleLimites(o).map((l) => <li key={l}><Coche taille={16} />{l}</li>)}
        <li><FichierExcel taille={16} />Export Excel, DQE et audit BET</li>
      </ul>
    </article>
  )
}
