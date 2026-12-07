import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { envoyer, get } from '../api'
import { useAbonnement } from '../abonnement'
import { useAuth } from '../auth'
import { date, LIBELLES_STATUT } from '../format'
import { Calendrier, Dossier, Eclair, Fleche, Loupe, Plan, Plus } from '../components/Icones'
import { Chargement, EtatVide } from '../components/Ui'
import type { Projet } from '../types'

/** Sans accents ni casse, pour la recherche. */
const plat = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

export default function Projets() {
  const qc = useQueryClient()
  const naviguer = useNavigate()
  const { utilisateur } = useAuth()
  const projets = useQuery({ queryKey: ['projets'], queryFn: () => get<Projet[]>('/projets') })
  const abonnement = useAbonnement()
  const bloque = !!abonnement.data?.controle && !abonnement.data.etat.acces
  const [nom, setNom] = useState('')
  const [recherche, setRecherche] = useState('')
  const creer = useMutation({
    mutationFn: (n: string) => envoyer<Projet>('POST', '/projets', { nom: n }),
    onSuccess: (p) => {
      qc.invalidateQueries({ queryKey: ['projets'] })
      qc.invalidateQueries({ queryKey: ['abonnement'] })
      naviguer(`/projets/${p.id}`)
    },
  })

  function valider(e: FormEvent) {
    e.preventDefault()
    if (nom.trim()) creer.mutate(nom.trim())
  }

  const liste = projets.data ?? []
  const visibles = liste.filter((p) => plat(p.nom).includes(plat(recherche.trim())))
  const plans = liste.reduce((s, p) => s + p.nb_documents, 0)
  const analyses = liste.filter((p) => p.derniere_analyse === 'terminee').length
  const prenom = utilisateur?.nom.trim().split(/\s+/)[0] ?? ''

  return (
    <div className="pile large">
      <section className="bandeau">
        <div className="bandeau-texte">
          <span className="surtitre">Espace {utilisateur?.entreprise}</span>
          <h1>Bonjour{prenom && `, ${prenom}`}</h1>
          <p>Créez un projet, déposez les plans BET, lancez l'analyse : le métré, le DQE et l'audit suivent.</p>
        </div>
        <form className="bandeau-form" onSubmit={valider}>
          <label htmlFor="nouveau-projet">Nouveau projet</label>
          <div className="ligne-form">
            <input id="nouveau-projet" placeholder="Ex. Immeuble R+2 Agadir" value={nom} disabled={bloque}
              onChange={(e) => setNom(e.target.value)} maxLength={200} />
            <button className="btn btn-orange" disabled={bloque || !nom.trim() || creer.isPending}>
              <Plus taille={18} />Créer le projet
            </button>
          </div>
        </form>
      </section>

      {creer.error && <div className="alerte alerte-erreur">{(creer.error as Error).message}</div>}
      {projets.error && <div className="alerte alerte-erreur">{(projets.error as Error).message}</div>}
      {projets.isLoading && <Chargement texte="Chargement des projets…" />}

      {liste.length > 0 && (
        <div className="indicateurs">
          <div className="indicateur"><span className="indicateur-icone"><Dossier /></span><div><span>Projets</span><strong>{liste.length}</strong></div></div>
          <div className="indicateur"><span className="indicateur-icone"><Plan /></span><div><span>Plans déposés</span><strong>{plans}</strong></div></div>
          <div className="indicateur"><span className="indicateur-icone"><Eclair /></span><div><span>Analyses terminées</span><strong>{analyses} / {liste.length}</strong></div></div>
        </div>
      )}

      {projets.data?.length === 0 && (
        <EtatVide icone={<Dossier taille={40} />} titre="Aucun projet pour l'instant">
          <p>{bloque
            ? 'Vous pourrez créer vos projets dès que votre abonnement sera ouvert : voir la page Abonnement.'
            : 'Donnez un nom à votre premier projet dans le bandeau ci-dessus, puis déposez ses plans BET (PDF ou images).'}</p>
        </EtatVide>
      )}

      {liste.length > 0 && (
        <>
          <div className="entete-liste">
            <h2>Mes projets</h2>
            {liste.length > 3 && (
              <label className="recherche">
                <Loupe taille={18} />
                <input type="search" placeholder="Rechercher un projet" value={recherche}
                  onChange={(e) => setRecherche(e.target.value)} aria-label="Rechercher un projet" />
              </label>
            )}
          </div>
          {visibles.length === 0 && <p className="muted">Aucun projet ne correspond à « {recherche} ».</p>}
          <div className="grille-projets">
            {visibles.map((p) => (
              <Link key={p.id} to={`/projets/${p.id}`} className="carte-projet">
                <div className="carte-projet-haut">
                  <span className="pastille-icone"><Dossier /></span>
                  {p.derniere_analyse
                    ? <span className={`badge badge-${p.derniere_analyse}`}>Analyse {LIBELLES_STATUT[p.derniere_analyse].toLowerCase()}</span>
                    : <span className="badge">Non analysé</span>}
                </div>
                <h3>{p.nom}</h3>
                <ul className="meta">
                  <li><Plan taille={16} />{p.nb_documents} plan{p.nb_documents > 1 ? 's' : ''}</li>
                  <li><Calendrier taille={16} />{date(p.modifie_le)}</li>
                </ul>
                <span className="carte-projet-ouvrir">Ouvrir le projet <Fleche taille={16} /></span>
              </Link>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
