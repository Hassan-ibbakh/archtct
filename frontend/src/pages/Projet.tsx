import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { envoyer, get } from '../api'
import type { Projet } from '../types'
import PlansAnalyse from '../components/PlansAnalyse'
import Metre from '../components/Metre'
import Bpu from '../components/Bpu'
import DqeVue from '../components/Dqe'
import AuditVue from '../components/Audit'

const ONGLETS = [
  { cle: 'plans', titre: '1. Plans & analyse' },
  { cle: 'metre', titre: '2. Métré assisté' },
  { cle: 'bpu', titre: '3. Prix (BPU)' },
  { cle: 'dqe', titre: '4. DQE' },
  { cle: 'audit', titre: '5. Audit BET' },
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

  if (projet.isLoading) return <p className="muted">Chargement…</p>
  if (projet.error || !projet.data)
    return (
      <div className="alerte alerte-erreur">
        {(projet.error as Error)?.message ?? 'Projet introuvable.'} <Link to="/projets">Retour aux projets</Link>
      </div>
    )
  const p = projet.data

  return (
    <>
      <div className="fil"><Link to="/projets">Projets</Link> / {p.nom}</div>
      <div className="entete-page">
        {edition === null ? (
          <h1 className="titre-editable" title="Cliquer pour renommer" onClick={() => setEdition(p.nom)}>{p.nom}</h1>
        ) : (
          <form className="ligne-form" onSubmit={(e) => { e.preventDefault(); if (edition.trim()) renommer.mutate(edition.trim()) }}>
            <input autoFocus value={edition} maxLength={200} onChange={(e) => setEdition(e.target.value)} />
            <button className="btn btn-primaire" disabled={renommer.isPending}>Renommer</button>
            <button type="button" className="btn" onClick={() => setEdition(null)}>Annuler</button>
          </form>
        )}
        <button
          className="btn btn-danger"
          disabled={supprimer.isPending}
          onClick={() => { if (confirm(`Supprimer définitivement le projet « ${p.nom} », ses plans et ses analyses ?`)) supprimer.mutate() }}
        >
          Supprimer le projet
        </button>
      </div>
      {(renommer.error || supprimer.error) && (
        <div className="alerte alerte-erreur">{((renommer.error || supprimer.error) as Error).message}</div>
      )}
      <nav className="onglets">
        {ONGLETS.map((o) => (
          <button key={o.cle} className={onglet === o.cle ? 'actif' : ''} onClick={() => setParams({ onglet: o.cle }, { replace: true })}>
            {o.titre}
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
    </>
  )
}
