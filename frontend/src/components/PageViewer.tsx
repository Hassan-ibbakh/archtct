import { useEffect, useState } from 'react'
import { imageProtegee } from '../api'
import type { DocumentPlan } from '../types'

interface Props {
  doc: DocumentPlan
  page: number
  onPage: (p: number) => void
  onFermer: () => void
}

/** Affiche une page de plan rendue par le serveur (PNG protégé par le jeton). */
export default function PageViewer({ doc, page, onPage, onFermer }: Props) {
  const [url, setUrl] = useState<string | null>(null)
  const [erreur, setErreur] = useState('')
  const [zoom, setZoom] = useState(false)

  useEffect(() => {
    let annule = false
    let cree: string | null = null
    setUrl(null)
    setErreur('')
    imageProtegee(`/documents/${doc.id}/pages/${page}.png?largeur=${zoom ? 3000 : 1600}`)
      .then((u) => { cree = u; if (annule) URL.revokeObjectURL(u); else setUrl(u) })
      .catch((e: Error) => { if (!annule) setErreur(e.message) })
    return () => { annule = true; if (cree) URL.revokeObjectURL(cree) }
  }, [doc.id, page, zoom])

  return (
    <div className="carte visionneuse">
      <div className="visionneuse-barre">
        <strong>{doc.nom}</strong>
        <span className="muted">page</span>
        <button className="btn btn-petit" disabled={page <= 1} onClick={() => onPage(page - 1)}>◀</button>
        <span>{page} / {doc.nb_pages}</span>
        <button className="btn btn-petit" disabled={page >= doc.nb_pages} onClick={() => onPage(page + 1)}>▶</button>
        <label className="case"><input type="checkbox" checked={zoom} onChange={(e) => setZoom(e.target.checked)} /> Haute résolution</label>
        <span className="espace" />
        <button className="btn btn-petit" onClick={onFermer}>Fermer</button>
      </div>
      <div className={`visionneuse-image ${zoom ? 'zoom' : ''}`}>
        {erreur ? <div className="alerte alerte-erreur">{erreur}</div> : url ? <img src={url} alt={`${doc.nom} page ${page}`} /> : <p className="muted">Rendu de la page…</p>}
      </div>
    </div>
  )
}
