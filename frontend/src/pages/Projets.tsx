import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { envoyer, get } from '../api'
import { date, LIBELLES_STATUT } from '../format'
import type { Projet } from '../types'

export default function Projets() {
  const qc = useQueryClient()
  const naviguer = useNavigate()
  const projets = useQuery({ queryKey: ['projets'], queryFn: () => get<Projet[]>('/projets') })
  const [nom, setNom] = useState('')
  const creer = useMutation({
    mutationFn: (n: string) => envoyer<Projet>('POST', '/projets', { nom: n }),
    onSuccess: (p) => {
      qc.invalidateQueries({ queryKey: ['projets'] })
      naviguer(`/projets/${p.id}`)
    },
  })

  function valider(e: FormEvent) {
    e.preventDefault()
    if (nom.trim()) creer.mutate(nom.trim())
  }

  return (
    <>
      <div className="entete-page">
        <h1>Projets</h1>
        <form className="ligne-form" onSubmit={valider}>
          <input placeholder="Nom du nouveau projet (ex. Immeuble R+2 Agadir)" value={nom} onChange={(e) => setNom(e.target.value)} maxLength={200} />
          <button className="btn btn-primaire" disabled={!nom.trim() || creer.isPending}>Créer le projet</button>
        </form>
      </div>
      {creer.error && <div className="alerte alerte-erreur">{(creer.error as Error).message}</div>}
      {projets.isLoading && <p className="muted">Chargement…</p>}
      {projets.error && <div className="alerte alerte-erreur">{(projets.error as Error).message}</div>}
      {projets.data?.length === 0 && (
        <div className="carte vide">
          <h3>Aucun projet pour l'instant</h3>
          <p className="muted">Créez un projet, déposez les plans BET (PDF ou images) puis lancez l'analyse.</p>
        </div>
      )}
      <div className="grille-projets">
        {projets.data?.map((p) => (
          <Link key={p.id} to={`/projets/${p.id}`} className="carte carte-projet">
            <h3>{p.nom}</h3>
            <p className="muted">{p.nb_documents} plan{p.nb_documents > 1 ? 's' : ''} · modifié le {date(p.modifie_le)}</p>
            {p.derniere_analyse && <span className={`badge badge-${p.derniere_analyse}`}>Analyse : {LIBELLES_STATUT[p.derniere_analyse]}</span>}
          </Link>
        ))}
      </div>
    </>
  )
}
