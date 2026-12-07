import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { envoyer, get } from '../api'
import { date, LIBELLES_STATUT } from '../format'
import type { Projet } from '../types'
import PlansAnalyse from '../components/PlansAnalyse'
import Metre from '../components/Metre'
import Bpu from '../components/Bpu'
import DqeVue from '../components/Dqe'
import AuditVue from '../components/Audit'
import { Bouclier, Calendrier, Chevron, Corbeille, Crayon, Etiquette, Plan, Regle, Tableau } from '../components/Icones'
import { Chargement } from '../components/Ui'

/** Les cinq étapes du parcours, du plan au chiffrage. */
const ETAPES = [
  { cle: 'plans', titre: 'Plans & analyse', aide: 'Déposer et lire les plans', icone: <Plan /> },
  { cle: 'metre', titre: 'Métré assisté', aide: 'Vérifier les quantités', icone: <Regle /> },
  { cle: 'bpu', titre: 'Prix (BPU)', aide: 'Vos prix unitaires', icone: <Etiquette /> },
  { cle: 'dqe', titre: 'DQE', aide: 'Chiffrage et export Excel', icone: <Tableau /> },
  { cle: 'audit', titre: 'Audit BET', aide: 'Pièces à demander', icone: <Bouclier /> },
] as const

export default function ProjetPage() {
  const id = Number(useParams().id)
  const [params, setParams] = useSearchParams()
  const onglet = params.get('onglet') ?? 'plans'
  const qc = useQueryClient()
  const naviguer = useNavigate()
  const projet = useQuery({ queryKey: ['projet', id], queryFn: () => get<Projet>(`/projets/${id}`), enabled: Number.isFinite(id) })
  const [edition, setEdition] = useState<string | null>(null)

  const renommer = useMutation({
    mutationFn: (nom: string) => envoyer<Projet>('PATCH', `/projets/${id}`, { nom }),
    onSuccess: (p) => {
      qc.setQueryData(['projet', id], p)
      qc.invalidateQueries({ queryKey: ['projets'] })
      setEdition(null)
    },
  })
  const supprimer = useMutation({
    mutationFn: () => envoyer<null>('DELETE', `/projets/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['projets'] })
      naviguer('/projets')
    },
  })

  if (projet.isLoading) return <Chargement texte="Ouverture du projet…" />
  if (projet.error || !projet.data)
    return (
      <div className="alerte alerte-erreur">
        {(projet.error as Error)?.message ?? 'Projet introuvable.'} <Link to="/projets">Retour aux projets</Link>
      </div>
    )
  const p = projet.data
  const rang = ETAPES.findIndex((e) => e.cle === onglet)

  return (
    <div className="pile large">
      <section className="entete-projet">
        <nav className="fil" aria-label="Fil d'Ariane">
          <Link to="/projets"><Chevron sens="gauche" taille={16} />Mes projets</Link>
        </nav>
        <div className="entete-projet-ligne">
          {edition === null ? (
            <h1>
              <button className="titre-editable" title="Renommer le projet" onClick={() => setEdition(p.nom)}>
                {p.nom}<Crayon taille={18} />
              </button>
            </h1>
          ) : (
            <form className="ligne-form" onSubmit={(e) => { e.preventDefault(); if (edition.trim()) renommer.mutate(edition.trim()) }}>
              <input autoFocus value={edition} maxLength={200} onChange={(e) => setEdition(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Escape') setEdition(null) }} aria-label="Nom du projet" />
              <button className="btn btn-primaire" disabled={renommer.isPending}>Renommer</button>
              <button type="button" className="btn" onClick={() => setEdition(null)}>Annuler</button>
            </form>
          )}
          <button
            className="btn btn-danger"
            disabled={supprimer.isPending}
            onClick={() => { if (confirm(`Supprimer définitivement le projet « ${p.nom} », ses plans et ses analyses ?`)) supprimer.mutate() }}
          >
            <Corbeille taille={18} />Supprimer
          </button>
        </div>
        <ul className="meta">
          <li><Plan taille={16} />{p.nb_documents} plan{p.nb_documents > 1 ? 's' : ''}</li>
          <li><Calendrier taille={16} />Modifié le {date(p.modifie_le)}</li>
          {p.derniere_analyse && <li><span className={`badge badge-${p.derniere_analyse}`}>Analyse {LIBELLES_STATUT[p.derniere_analyse].toLowerCase()}</span></li>}
        </ul>
      </section>

      {(renommer.error || supprimer.error) && (
        <div className="alerte alerte-erreur">{((renommer.error || supprimer.error) as Error).message}</div>
      )}

      <nav className="etapes" aria-label="Étapes du projet">
        {ETAPES.map((e, i) => (
          <button key={e.cle} className={`etape ${i === rang ? 'active' : ''} ${i < rang ? 'passee' : ''}`}
            aria-current={i === rang ? 'step' : undefined} onClick={() => setParams({ onglet: e.cle }, { replace: true })}>
            <span className="etape-icone">{e.icone}<span className="etape-numero">{i + 1}</span></span>
            <span className="etape-texte"><strong>{e.titre}</strong><small>{e.aide}</small></span>
          </button>
        ))}
      </nav>

      <section className="panneau">
        {onglet === 'plans' && <PlansAnalyse projetId={id} />}
        {onglet === 'metre' && <Metre projetId={id} />}
        {onglet === 'bpu' && <Bpu />}
        {onglet === 'dqe' && <DqeVue projetId={id} nomProjet={p.nom} />}
        {onglet === 'audit' && <AuditVue projetId={id} />}
      </section>
    </div>
  )
}
