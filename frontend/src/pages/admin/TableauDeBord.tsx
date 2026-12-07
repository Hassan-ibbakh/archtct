import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { get } from '../../api'
import { BadgeAbonnement, MODES_PAIEMENT } from '../../abonnement'
import { useAuth } from '../../auth'
import { dh, entier, jour, nomMois } from '../../format'
import { Attention, Calendrier, Coche, Courbe, DocumentLoupe, Etiquette, Fleche, Personnes, Tableau } from '../../components/Icones'
import { Chargement, EnTetePage, EnTeteSection } from '../../components/Ui'
import type { EntrepriseAdmin, StatutAbonnement, TableauDeBord as Donnees } from '../../types'

const STATUTS: StatutAbonnement[] = ['en_attente', 'essai', 'actif', 'expire', 'suspendu']
const fiche = (id: number) => `/admin/clients?fiche=${id}`
const pluriel = (n: number, mot: string) => `${entier(n)} ${mot}${n > 1 ? 's' : ''}`

/** Tableau de bord de l'administration : revenus, clients, actions à mener, activité de la plateforme. */
export default function TableauDeBord() {
  const { utilisateur } = useAuth()
  const q = useQuery({ queryKey: ['admin-tableau'], queryFn: () => get<Donnees>('/admin/tableau-de-bord') })
  if (q.isLoading) return <Chargement texte="Chargement du tableau de bord…" />
  if (q.error || !q.data) return <div className="alerte alerte-erreur">{(q.error as Error)?.message}</div>
  const t = q.data
  const k = t.indicateurs
  const prenom = utilisateur?.nom.trim().split(/\s+/)[0] ?? ''
  const aujourdhui = new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

  return (
    <div className="pile large">
      <EnTetePage surtitre="Administration MÉTRIXIA" titre="Tableau de bord"
        actions={<Link className="btn btn-primaire" to="/admin/clients"><Personnes taille={18} />Gérer les clients</Link>}>
        Bonjour {prenom}, nous sommes le {aujourdhui}.
      </EnTetePage>

      {k.a_valider > 0 && (
        <Link to="/admin/clients?filtre=en_attente" className="alerte-action">
          <Attention taille={20} />
          <span><strong>{pluriel(k.a_valider, 'inscription')} à valider.</strong> Ouvrez un essai ou activez une offre pour donner l'accès.</span>
          <span className="alerte-action-lien">Valider<Fleche taille={18} /></span>
        </Link>
      )}

      <div className="indicateurs indicateurs-tdb">
        <Kpi total icone={<Tableau />} libelle="Encaissé ce mois (TTC)" valeur={dh(k.encaisse_mois_ttc)}
          detail={`Depuis janvier : ${dh(k.encaisse_annee_ttc)}`} />
        <Kpi icone={<Courbe />} libelle="Revenu mensuel récurrent (HT)" valeur={dh(k.revenu_mensuel_ht)}
          detail="Abonnements actifs, annuels ramenés au mois" />
        <Kpi icone={<Coche />} ton="ok" libelle="Abonnés actifs" valeur={entier(k.actifs)}
          detail={`${pluriel(k.essais, 'essai')} en cours · ${pluriel(k.clients, 'client')} au total`} />
        <Kpi icone={<Calendrier />} ton={k.expirent_7j ? 'attention' : ''} libelle="Échéances sous 7 jours" valeur={entier(k.expirent_7j)}
          detail="Abonnements et essais à renouveler" />
        <Kpi icone={<DocumentLoupe taille={22} />} libelle="Pages analysées ce mois" valeur={entier(k.pages_mois)}
          detail={`${pluriel(k.analyses_mois, 'analyse')}${k.analyses_erreur_mois ? ` · ${k.analyses_erreur_mois} en erreur` : ''} · ${pluriel(k.projets, 'projet')}`} />
      </div>

      <div className="grille-tdb">
        <section className="carte">
          <EnTeteSection icone={<Courbe />} titre="Encaissements des 12 derniers mois" sousTitre="Paiements enregistrés, en dirhams TTC." />
          <Histogramme libelle="Encaissements mensuels en dirhams TTC" format={dh} formatAxe={(v) => entier(v)}
            donnees={t.revenus.map((r) => ({ mois: r.mois, valeur: r.montant_ttc }))}
            vide="Aucun encaissement enregistré sur la période." />
        </section>

        <section className="carte">
          <EnTeteSection icone={<Personnes />} titre="Clients par statut" sousTitre={k.clients > 1 ? `${k.clients} entreprises clientes` : `${k.clients} entreprise cliente`} />
          <ul className="repartition">
            {STATUTS.map((s) => (
              <li key={s}>
                <Link to={`/admin/clients?filtre=${s}`}>
                  <BadgeAbonnement statut={s} />
                  <span className="repartition-barre" aria-hidden><span style={{ width: `${k.clients ? (100 * t.statuts[s]) / k.clients : 0}%` }} /></span>
                  <strong>{t.statuts[s]}</strong>
                </Link>
              </li>
            ))}
          </ul>
          <h4 className="sous-titre-carte">Abonnés par offre</h4>
          <ul className="liste-offres-tdb">
            {t.offres.map((o) => <li key={o.code}><span>{o.nom}</span><strong>{o.abonnes}</strong></li>)}
          </ul>
        </section>
      </div>

      <div className="grille-3">
        <section className="carte">
          <EnTeteSection icone={<Attention />} titre="À valider" sousTitre="Inscriptions en attente d'un essai ou d'une offre." />
          <ListeClients clients={t.a_valider} vide="Aucune inscription en attente."
            droite={(e) => <small className="muted">{jour(e.inscrite_le)}</small>} />
          {k.a_valider > t.a_valider.length && <Link className="lien-suite" to="/admin/clients?filtre=en_attente">Voir les {k.a_valider}<Fleche taille={16} /></Link>}
        </section>

        <section className="carte">
          <EnTeteSection icone={<Calendrier />} titre="Échéances sous 30 jours" sousTitre="À relancer pour le renouvellement." />
          <ListeClients clients={t.echeances} vide="Aucune échéance dans les 30 prochains jours."
            sousLigne={(e) => `${e.etat.statut === 'essai' ? 'Essai' : e.etat.nom_offre} · fin le ${jour(e.etat.fin)}`}
            droite={(e) => <span className={`jours ${(e.etat.jours_restants ?? 0) <= 7 ? 'proche' : ''}`}>{e.etat.jours_restants} j</span>} />
        </section>

        <section className="carte">
          <EnTeteSection icone={<Etiquette />} titre="Derniers paiements" sousTitre="Saisis à réception du virement ou du chèque." />
          {t.derniers_paiements.length === 0 ? <p className="muted">Aucun paiement enregistré.</p> : (
            <ul className="liste-tdb">
              {t.derniers_paiements.map((p) => (
                <li key={p.id}>
                  <Link to={fiche(p.entreprise_id)}>
                    <span className="liste-tdb-texte"><strong>{p.entreprise}</strong>
                      <small>{p.nom_offre} ({p.periodicite}) · {MODES_PAIEMENT[p.mode] ?? p.mode} · {jour(p.date_paiement)}</small></span>
                    <strong className="montant">{dh(p.montant_ttc)}</strong>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div className="grille-tdb">
        <section className="carte">
          <EnTeteSection icone={<DocumentLoupe taille={22} />} titre="Pages analysées par mois" sousTitre="Plans lus par l'IA pour l'ensemble des clients." />
          <Histogramme libelle="Pages analysées par mois" format={(v) => pluriel(v, 'page')} formatAxe={(v) => entier(v)}
            donnees={t.activite.map((a) => ({ mois: a.mois, valeur: a.pages, detail: pluriel(a.analyses, 'analyse') }))}
            vide="Aucune analyse sur la période." />
        </section>
        <section className="carte">
          <EnTeteSection icone={<Personnes />} titre="Dernières inscriptions" />
          <ListeClients clients={t.inscriptions} vide="Aucune inscription pour l'instant."
            droite={(e) => <BadgeAbonnement statut={e.etat.statut} />} />
        </section>
      </div>
    </div>
  )
}

function Kpi({ icone, libelle, valeur, detail, ton = '', total = false }: {
  icone: ReactNode; libelle: string; valeur: string; detail: string; ton?: string; total?: boolean
}) {
  return (
    <div className={`indicateur ${total ? 'indicateur-total' : ''} ${ton}`}>
      <span className="indicateur-icone">{icone}</span>
      <div><span>{libelle}</span><strong>{valeur}</strong><small>{detail}</small></div>
    </div>
  )
}

function ListeClients({ clients, vide, sousLigne, droite }: {
  clients: EntrepriseAdmin[]; vide: string; sousLigne?: (e: EntrepriseAdmin) => string; droite: (e: EntrepriseAdmin) => ReactNode
}) {
  if (clients.length === 0) return <p className="muted">{vide}</p>
  return (
    <ul className="liste-tdb">
      {clients.map((e) => (
        <li key={e.id}>
          <Link to={fiche(e.id)}>
            <span className="liste-tdb-texte"><strong>{e.nom}</strong>
              <small>{sousLigne ? sousLigne(e) : e.utilisateur ? `${e.utilisateur.nom} · ${e.utilisateur.email}` : 'aucun utilisateur'}</small></span>
            {droite(e)}
          </Link>
        </li>
      ))}
    </ul>
  )
}

/** Arrondi « lisible » du maximum de l'axe : 1, 2 ou 5 × 10^n. */
function maximumAxe(v: number) {
  if (v <= 0) return 1
  const p = 10 ** Math.floor(Math.log10(v))
  return ([1, 2, 5, 10].find((m) => m * p >= v) ?? 10) * p
}

/** Histogramme mensuel (une série) : barres fines, axe discret, info-bulle au survol ou au clavier, table pour les lecteurs d'écran. */
function Histogramme({ donnees, libelle, format, formatAxe, vide }: {
  donnees: { mois: string; valeur: number; detail?: string }[]; libelle: string
  format: (v: number) => string; formatAxe: (v: number) => string; vide: string
}) {
  const [actif, setActif] = useState<number | null>(null)
  const max = maximumAxe(Math.max(...donnees.map((d) => d.valeur)))
  const toutVide = donnees.every((d) => d.valeur === 0)
  const choisi = actif == null ? null : donnees[actif]
  return (
    <div className="histo">
      <div className="histo-zone" onMouseLeave={() => setActif(null)}>
        <div className="histo-axe" aria-hidden>
          {[max, max / 2, 0].map((v) => <span key={v}>{formatAxe(v)}</span>)}
        </div>
        <div className="histo-plot" aria-hidden>
          <div className="histo-grille"><i /><i /><i /></div>
          {donnees.map((d, i) => (
            <div key={d.mois} className={`histo-col ${actif === i ? 'actif' : ''}`} onMouseEnter={() => setActif(i)}>
              <div className="histo-barre" style={{ height: `${(100 * d.valeur) / max}%` }} />
            </div>
          ))}
          {choisi && actif != null && (
            <div className="histo-bulle" style={{ left: `${((actif + 0.5) * 100) / donnees.length}%` }}>
              <small>{nomMois(choisi.mois, true)}</small>
              <strong>{format(choisi.valeur)}</strong>
              {choisi.detail && <small>{choisi.detail}</small>}
            </div>
          )}
          {toutVide && <p className="histo-vide">{vide}</p>}
        </div>
      </div>
      <div className="histo-mois" aria-hidden>
        <span />
        <div>{donnees.map((d, i) => <span key={d.mois} className={i === donnees.length - 1 ? 'courant' : ''}>{nomMois(d.mois)}</span>)}</div>
      </div>
      <table className="lecteur-ecran">
        <caption>{libelle}</caption>
        <thead><tr><th>Mois</th><th>Valeur</th></tr></thead>
        <tbody>{donnees.map((d) => <tr key={d.mois}><td>{nomMois(d.mois, true)}</td><td>{format(d.valeur)}{d.detail && ` (${d.detail})`}</td></tr>)}</tbody>
      </table>
    </div>
  )
}
