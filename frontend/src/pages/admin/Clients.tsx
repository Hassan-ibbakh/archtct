import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { envoyer, get } from '../../api'
import { BadgeAbonnement, Jauge, LIBELLES_ABONNEMENT, MODES_PAIEMENT } from '../../abonnement'
import { dh, entier, jour } from '../../format'
import { Attention, Calendrier, Coche, Corbeille, Croix, Dossier, Eclair, Enveloppe, Loupe, Personnes, Tableau } from '../../components/Icones'
import { Chargement, EnTetePage, EnTeteSection } from '../../components/Ui'
import type { DetailAdmin, ListeAdmin, Offre, StatutAbonnement } from '../../types'

type Filtre = 'tous' | StatutAbonnement
const FILTRES: Filtre[] = ['tous', 'en_attente', 'essai', 'actif', 'expire', 'suspendu']
const plat = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
const aujourdhui = () => new Date().toISOString().slice(0, 10)

/** Administration : clients et abonnements (validation des inscriptions, essais, offres, paiements). */
export default function Clients() {
  const liste = useQuery({ queryKey: ['admin-entreprises'], queryFn: () => get<ListeAdmin>('/admin/entreprises') })
  const [recherche, setRecherche] = useState('')
  // Filtre et fiche ouverte dans l'adresse (?filtre=en_attente&fiche=12) : liens directs depuis le tableau
  // de bord, et le bouton Retour du navigateur referme la fiche.
  const [params, setParams] = useSearchParams()
  const choisie = Number(params.get('fiche')) || null
  const filtre: Filtre = FILTRES.find((f) => f === params.get('filtre')) ?? 'tous'
  const regler = (cle: string, valeur: string | null) => {
    const p = new URLSearchParams(params)
    if (valeur) p.set(cle, valeur); else p.delete(cle)
    setParams(p)
  }
  const setChoisie = (id: number | null) => regler('fiche', id ? String(id) : null)
  const setFiltre = (f: Filtre) => regler('filtre', f === 'tous' ? null : f)

  if (liste.isLoading) return <Chargement texte="Chargement des entreprises…" />
  if (liste.error || !liste.data) return <div className="alerte alerte-erreur">{(liste.error as Error)?.message}</div>
  const { entreprises, indicateurs: k } = liste.data
  const q = plat(recherche.trim())
  const visibles = entreprises.filter((e) => (filtre === 'tous' || (!e.admin && e.etat.statut === filtre)) &&
    (!q || plat(`${e.nom} ${e.utilisateur?.nom ?? ''} ${e.utilisateur?.email ?? ''}`).includes(q)))
  const compte = (f: Filtre) => (f === 'tous' ? entreprises.length : entreprises.filter((e) => !e.admin && e.etat.statut === f).length)

  return (
    <div className="pile large">
      <EnTetePage surtitre="Administration MÉTRIXIA" titre="Clients et abonnements">
        Validez les inscriptions, ouvrez les essais, activez les offres à réception du paiement.
      </EnTetePage>

      <div className="indicateurs">
        <Indicateur icone={<Attention />} libelle="Inscriptions à valider" valeur={k.a_valider} ton={k.a_valider ? 'attention' : ''} onClick={() => setFiltre('en_attente')} />
        <Indicateur icone={<Eclair />} libelle="En essai" valeur={k.essais} onClick={() => setFiltre('essai')} />
        <Indicateur icone={<Coche />} libelle="Abonnés actifs" valeur={k.actifs} ton="ok" onClick={() => setFiltre('actif')} />
        <Indicateur icone={<Calendrier />} libelle="Échéance sous 7 jours" valeur={k.expirent_7j} ton={k.expirent_7j ? 'attention' : ''} />
        <div className="indicateur indicateur-total"><span className="indicateur-icone"><Tableau /></span>
          <div><span>Encaissé ce mois (TTC)</span><strong>{dh(k.encaisse_mois_ttc)}</strong></div></div>
      </div>

      <div className="carte">
        <div className="barre-filtres">
          <div className="filtres" role="tablist">
            {FILTRES.map((f) => (
              <button key={f} role="tab" aria-selected={filtre === f} className={filtre === f ? 'actif' : ''} onClick={() => setFiltre(f)}>
                {f === 'tous' ? 'Toutes' : LIBELLES_ABONNEMENT[f]} <span className="compteur">{compte(f)}</span>
              </button>
            ))}
          </div>
          <label className="recherche">
            <Loupe taille={18} />
            <input type="search" placeholder="Entreprise, nom ou e-mail" value={recherche}
              onChange={(e) => setRecherche(e.target.value)} aria-label="Rechercher une entreprise" />
          </label>
        </div>
        <div className="defilement">
          <table className="tableau colonne-libelle tableau-cliquable">
            <thead><tr><th>Entreprise</th><th>Inscrite le</th><th>Statut</th><th>Offre</th><th>Échéance</th><th className="num">Pages ce mois</th><th>Dernier paiement</th><th></th></tr></thead>
            <tbody>
              {visibles.map((e) => (
                <tr key={e.id} onClick={() => setChoisie(e.id)} className={choisie === e.id ? 'selection' : ''}>
                  <td>{e.nom}<small className="sous-ligne">{e.utilisateur ? `${e.utilisateur.nom} · ${e.utilisateur.email}` : 'aucun utilisateur'}</small></td>
                  <td>{jour(e.inscrite_le)}</td>
                  <td>{e.admin ? <span className="badge badge-admin">Administrateur</span> : <BadgeAbonnement statut={e.etat.statut} />}</td>
                  <td>{e.etat.nom_offre || '—'}{e.etat.periodicite && <small className="sous-ligne">{e.etat.periodicite}</small>}</td>
                  <td>{jour(e.etat.fin)}{e.etat.jours_restants != null && <small className={`sous-ligne ${e.etat.jours_restants <= 7 ? 'texte-orange' : ''}`}>{e.etat.jours_restants} j</small>}</td>
                  <td className="num">{entier(e.etat.pages_mois)}{e.etat.pages_max != null && <small className="muted"> / {entier(e.etat.pages_max)}</small>}</td>
                  <td>{e.dernier_paiement ? <>{dh(e.dernier_paiement.montant_ttc)}<small className="sous-ligne">{jour(e.dernier_paiement.date_paiement)}</small></> : '—'}</td>
                  <td className="actions"><button className="btn btn-petit">Gérer</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {visibles.length === 0 && <p className="muted centre-texte">Aucune entreprise dans cette sélection.</p>}
      </div>

      {choisie != null && <Fiche key={choisie} id={choisie} catalogue={liste.data} fermer={() => setChoisie(null)} />}
    </div>
  )
}

function Indicateur({ icone, libelle, valeur, ton = '', onClick }: { icone: ReactNode; libelle: string; valeur: number; ton?: string; onClick?: () => void }) {
  const contenu = <><span className="indicateur-icone">{icone}</span><div><span>{libelle}</span><strong>{valeur}</strong></div></>
  return onClick
    ? <button type="button" className={`indicateur indicateur-bouton ${ton}`} onClick={onClick}>{contenu}</button>
    : <div className={`indicateur ${ton}`}>{contenu}</div>
}

/** Fiche d'une entreprise (panneau latéral) : actions sur l'abonnement et historique. */
function Fiche({ id, catalogue, fermer }: { id: number; catalogue: ListeAdmin; fermer: () => void }) {
  const qc = useQueryClient()
  const fiche = useQuery({ queryKey: ['admin-entreprise', id], queryFn: () => get<DetailAdmin>(`/admin/entreprises/${id}`) })
  const [info, setInfo] = useState('')
  useEffect(() => {
    const h = (ev: KeyboardEvent) => { if (ev.key === 'Escape') fermer() }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [fermer])

  const action = useMutation({
    mutationFn: ({ chemin, corps, methode = 'POST' }: { chemin: string; corps?: unknown; methode?: 'POST' | 'DELETE'; message: string }) =>
      envoyer<DetailAdmin | null>(methode, chemin, corps),
    onSuccess: (d, v) => {
      if (d) qc.setQueryData(['admin-entreprise', id], d)
      else qc.invalidateQueries({ queryKey: ['admin-entreprise', id] })
      qc.invalidateQueries({ queryKey: ['admin-entreprises'] })
      qc.invalidateQueries({ queryKey: ['admin-tableau'] })
      qc.invalidateQueries({ queryKey: ['abonnement'] })
      setInfo(v.message)
    },
  })

  const d = fiche.data
  return (
    <div className="voile" onClick={fermer}>
      <aside className="tiroir" role="dialog" aria-modal="true" aria-label="Fiche entreprise" onClick={(ev) => ev.stopPropagation()}>
        <div className="tiroir-entete">
          <span className="pastille-icone"><Dossier /></span>
          <div>
            <h2>{d?.nom ?? '…'}</h2>
            {d?.utilisateur && (
              <p className="muted">
                <span className="avec-icone"><Personnes taille={16} />{d.utilisateur.nom}</span>{' '}
                <a className="avec-icone" href={`mailto:${d.utilisateur.email}`}><Enveloppe taille={16} />{d.utilisateur.email}</a>
              </p>
            )}
            {d && (d.coordonnees.ice || d.coordonnees.telephone || d.coordonnees.adresse || d.coordonnees.ville) && (
              <p className="muted coordonnees-fiche">
                {d.coordonnees.ice && <span>ICE {d.coordonnees.ice}</span>}
                {d.coordonnees.telephone && <a href={`tel:${d.coordonnees.telephone.replace(/\s/g, '')}`}>{d.coordonnees.telephone}</a>}
                {(d.coordonnees.adresse || d.coordonnees.ville) && (
                  <span>{[d.coordonnees.adresse, d.coordonnees.ville].filter(Boolean).join(', ')}</span>
                )}
              </p>
            )}
          </div>
          <button className="btn btn-petit btn-carre" onClick={fermer} aria-label="Fermer"><Croix taille={18} /></button>
        </div>
        {!d ? <Chargement /> : (
          <div className="tiroir-corps">
            <div className="resume-abonnement">
              <BadgeAbonnement statut={d.etat.statut} />
              {d.etat.statut !== 'essai' && <span><strong>{d.etat.nom_offre || 'Aucune offre'}</strong>{d.etat.periodicite && ` · ${d.etat.periodicite}`}</span>}
              <span className="muted">Inscrite le {jour(d.inscrite_le)}</span>
              {d.etat.fin && <span className="muted">Fin : {jour(d.etat.fin)}{d.etat.jours_restants != null && ` (${d.etat.jours_restants} j)`}</span>}
              {d.etat.motif_suspension && <span className="texte-alerte">Motif : {d.etat.motif_suspension}</span>}
            </div>
            {d.etat.acces && (
              <div className="grille-2">
                <Jauge libelle="Pages ce mois" valeur={d.etat.pages_mois} max={d.etat.pages_max} unite="pages" />
                <Jauge libelle="Projets" valeur={d.etat.projets} max={d.etat.projets_max} unite="projets" />
              </div>
            )}
            {d.admin && <div className="alerte">Entreprise d'un administrateur : aucune limite ne s'applique, il n'y a pas d'abonnement à gérer.</div>}
            {info && <div className="alerte alerte-ok" role="status">{info}</div>}
            {action.error && <div className="alerte alerte-erreur">{(action.error as Error).message}</div>}

            {d.etat.statut !== 'actif' && d.etat.statut !== 'suspendu' && (
              <FormEssai encours={action.isPending} statut={d.etat.statut}
                valider={(jours) => action.mutate({ chemin: `/admin/entreprises/${id}/essai`, corps: { jours }, message: `Essai ouvert pour ${jours} jours.` })} />
            )}
            <FormActivation offres={catalogue.offres} tva={catalogue.tva} encours={action.isPending}
              renouvellement={d.etat.statut === 'actif'} offreActuelle={d.etat.offre} periodiciteActuelle={d.etat.periodicite}
              valider={(corps, message) => action.mutate({ chemin: `/admin/entreprises/${id}/activer`, corps, message })} />
            {d.etat.statut === 'suspendu' ? (
              <button className="btn" disabled={action.isPending}
                onClick={() => action.mutate({ chemin: `/admin/entreprises/${id}/reactiver`, message: 'Abonnement réactivé.' })}>
                <Coche taille={18} />Lever la suspension
              </button>
            ) : (d.etat.statut === 'essai' || d.etat.statut === 'actif') && (
              <FormSuspension encours={action.isPending}
                valider={(motif) => action.mutate({ chemin: `/admin/entreprises/${id}/suspendre`, corps: { motif }, message: 'Abonnement suspendu.' })} />
            )}

            <section>
              <h3>Paiements</h3>
              {d.paiements.length === 0 ? <p className="muted">Aucun paiement enregistré.</p> : (
                <ul className="liste-paiements">
                  {d.paiements.map((p) => (
                    <li key={p.id}>
                      <div>
                        <strong>{dh(p.montant_ttc)}</strong> <span className="muted">· {MODES_PAIEMENT[p.mode] ?? p.mode} · {jour(p.date_paiement)}</span>
                        <small className="sous-ligne">{p.nom_offre} ({p.periodicite}) : {jour(p.periode_debut)} → {jour(p.periode_fin)}
                          {p.numero_facture && ` · facture ${p.numero_facture}`}{p.reference && ` · réf. ${p.reference}`}</small>
                      </div>
                      <button className="btn btn-petit btn-icone" title="Supprimer cette saisie (la date de fin ne change pas)"
                        aria-label="Supprimer le paiement" disabled={action.isPending}
                        onClick={() => { if (confirm('Supprimer ce paiement ? La date de fin de l\'abonnement ne sera pas modifiée.')) action.mutate({ chemin: `/admin/paiements/${p.id}`, methode: 'DELETE', message: 'Paiement supprimé.' }) }}>
                        <Corbeille taille={16} />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            {d.consommation.length > 0 && (
              <section>
                <h3>Consommation</h3>
                <table className="tableau">
                  <thead><tr><th>Mois</th><th className="num">Analyses</th><th className="num">Pages</th></tr></thead>
                  <tbody>{d.consommation.map((c) => <tr key={c.mois}><td>{c.mois}</td><td className="num">{c.analyses}</td><td className="num">{entier(c.pages)}</td></tr>)}</tbody>
                </table>
              </section>
            )}
          </div>
        )}
      </aside>
    </div>
  )
}

function FormEssai({ statut, encours, valider }: { statut: StatutAbonnement; encours: boolean; valider: (jours: number) => void }) {
  const [jours, setJours] = useState(14)
  return (
    <form className="bloc-action" onSubmit={(e) => { e.preventDefault(); valider(jours) }}>
      <EnTeteSection icone={<Eclair />}
        titre={statut === 'en_attente' ? "Valider l'inscription : ouvrir l'essai" : statut === 'essai' ? "Prolonger l'essai" : 'Ouvrir un nouvel essai'}
        sousTitre={statut === 'essai' ? "Nouvelle période d'essai à partir d'aujourd'hui." : "Accès complet avec les volumes de l'essai (3 projets, 60 pages par mois)."} />
      <div className="ligne-form">
        <label className="champ-court">Durée (jours)
          <input type="number" min={1} max={90} value={jours} onChange={(e) => setJours(Number(e.target.value))} required />
        </label>
        <button className="btn btn-orange" disabled={encours}><Coche taille={18} />Ouvrir l'essai</button>
      </div>
    </form>
  )
}

function FormActivation({ offres, tva, encours, renouvellement, offreActuelle, periodiciteActuelle, valider }: {
  offres: Offre[]; tva: number; encours: boolean; renouvellement: boolean; offreActuelle: string; periodiciteActuelle: string
  valider: (corps: unknown, message: string) => void
}) {
  const [offre, setOffre] = useState(offres.some((o) => o.code === offreActuelle) ? offreActuelle : offres[0]?.code ?? '')
  const [periodicite, setPeriodicite] = useState<'mensuel' | 'annuel'>(periodiciteActuelle === 'annuel' ? 'annuel' : 'mensuel')
  const [avecPaiement, setAvecPaiement] = useState(true)
  const o = offres.find((x) => x.code === offre)
  const prixHt = o ? (periodicite === 'annuel' ? o.prix_annuel_ht : o.prix_mensuel_ht) : null
  const ttcPropose = prixHt == null ? '' : String(Math.round(prixHt * (1 + tva) * 100) / 100)
  const [paiement, setPaiement] = useState({ montant_ttc: ttcPropose, mode: 'virement', date_paiement: aujourdhui(), reference: '', numero_facture: '' })
  useEffect(() => setPaiement((p) => ({ ...p, montant_ttc: ttcPropose })), [ttcPropose])
  const maj = (k: keyof typeof paiement) => (e: { target: { value: string } }) => setPaiement({ ...paiement, [k]: e.target.value })

  function soumettre(e: FormEvent) {
    e.preventDefault()
    const corps = { offre, periodicite, paiement: avecPaiement ? { ...paiement, montant_ttc: Number(paiement.montant_ttc.replace(',', '.')) } : null }
    valider(corps, `${o?.nom} ${renouvellement ? 'renouvelée' : 'activée'} (${periodicite})${avecPaiement ? ', paiement enregistré' : ''}.`)
  }

  return (
    <form className="bloc-action" onSubmit={soumettre}>
      <EnTeteSection icone={<Coche />} titre={renouvellement ? "Renouveler ou changer d'offre" : 'Activer une offre'}
        sousTitre={renouvellement ? 'La nouvelle période commence à la fin de la période en cours.' : "La période commence aujourd'hui."} />
      <div className="grille-2">
        <label>Offre
          <select value={offre} onChange={(e) => setOffre(e.target.value)}>
            {offres.map((x) => <option key={x.code} value={x.code}>{x.nom}</option>)}
          </select>
        </label>
        <label>Périodicité
          <select value={periodicite} onChange={(e) => setPeriodicite(e.target.value as 'mensuel' | 'annuel')}>
            <option value="mensuel">Mensuelle{o?.prix_mensuel_ht != null && ` — ${entier(o.prix_mensuel_ht)} DH HT`}</option>
            <option value="annuel">Annuelle{o?.prix_annuel_ht != null && ` — ${entier(o.prix_annuel_ht)} DH HT`}</option>
          </select>
        </label>
      </div>
      <label className="case"><input type="checkbox" checked={avecPaiement} onChange={(e) => setAvecPaiement(e.target.checked)} /> Enregistrer le paiement reçu</label>
      {avecPaiement && (
        <div className="grille-2">
          <label>Montant reçu (DH TTC)
            <input className="num" inputMode="decimal" required value={paiement.montant_ttc} onChange={maj('montant_ttc')} />
          </label>
          <label>Mode
            <select value={paiement.mode} onChange={maj('mode')}>
              {Object.entries(MODES_PAIEMENT).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label>Date de réception
            <input type="date" required value={paiement.date_paiement} onChange={maj('date_paiement')} />
          </label>
          <label>N° de facture
            <input value={paiement.numero_facture} maxLength={60} onChange={maj('numero_facture')} placeholder="ex. F-2027-001" />
          </label>
          <label className="pleine-largeur">Référence du virement ou du chèque
            <input value={paiement.reference} maxLength={120} onChange={maj('reference')} />
          </label>
        </div>
      )}
      <button className="btn btn-primaire" disabled={encours || !offre}><Coche taille={18} />{renouvellement ? 'Renouveler' : "Activer l'offre"}</button>
    </form>
  )
}

function FormSuspension({ encours, valider }: { encours: boolean; valider: (motif: string) => void }) {
  const [ouvert, setOuvert] = useState(false)
  const [motif, setMotif] = useState('')
  if (!ouvert) return <button className="btn btn-danger" onClick={() => setOuvert(true)}><Attention taille={18} />Suspendre l'abonnement</button>
  return (
    <form className="bloc-action danger" onSubmit={(e) => { e.preventDefault(); valider(motif); setOuvert(false) }}>
      <label>Motif (affiché au client)
        <input value={motif} maxLength={500} onChange={(e) => setMotif(e.target.value)} placeholder="ex. Facture F-2027-001 impayée" autoFocus />
      </label>
      <div className="barre-actions">
        <button className="btn btn-danger" disabled={encours}>Confirmer la suspension</button>
        <button type="button" className="btn" onClick={() => setOuvert(false)}>Annuler</button>
      </div>
    </form>
  )
}
