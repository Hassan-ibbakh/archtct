import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { get } from '../api'
import { dh, quantite } from '../format'
import type { Audit } from '../types'

// Statuts produits par agent_metre/audit/audit_bet_local.py
const classeStatut = (s: string) =>
  s.startsWith('SANS OBJET') ? '' : s.startsWith('MÉTRÉ ASSISTÉ') || s.startsWith('QUANTITÉ LUE') ? 'ok' : 'attention'

export default function AuditVue({ projetId }: { projetId: number }) {
  const audit = useQuery({ queryKey: ['audit', projetId], queryFn: () => get<Audit>(`/projets/${projetId}/audit`) })
  const [copie, setCopie] = useState(false)

  if (audit.isLoading) return <p className="muted">Audit en cours…</p>
  if (audit.error || !audit.data) return <div className="alerte alerte-erreur">{(audit.error as Error)?.message}</div>
  const a = audit.data

  function copier() {
    navigator.clipboard.writeText(a.texte).then(() => { setCopie(true); setTimeout(() => setCopie(false), 2000) })
  }
  function enregistrer() {
    const url = URL.createObjectURL(new Blob([a.texte], { type: 'text/plain;charset=utf-8' }))
    const lien = document.createElement('a')
    lien.href = url
    lien.download = 'audit_BET.txt'
    lien.click()
    setTimeout(() => URL.revokeObjectURL(url), 10_000)
  }

  return (
    <div className="pile">
      <div className="indicateurs">
        <div className="indicateur"><span>Plans analysés</span><strong>{a.fichiers} fichier(s) · {a.pages} page(s)</strong></div>
        <div className="indicateur ok"><span>Postes quantifiables</span><strong>{a.postes_quantifiables}</strong></div>
        <div className="indicateur attention"><span>Postes non quantifiables</span><strong>{a.postes_non_quantifiables}</strong></div>
        <div className="indicateur"><span>Sous-total partiel HT</span><strong>{dh(a.sous_total_partiel)}</strong></div>
      </div>
      <p className="muted">Pour chaque poste : ce qui a été lu, ce qui manque et la pièce à demander au bureau d'études.</p>
      <div className="defilement">
        <table className="tableau">
          <thead><tr><th>Poste</th><th>Statut</th><th className="num">Quantité</th><th>Données lues</th><th>Manque</th><th>Action / pièce à demander</th></tr></thead>
          <tbody>
            {a.lignes.map((l) => (
              <tr key={l.poste}>
                <td>{l.poste}</td>
                <td><span className={`badge badge-${classeStatut(l.statut)}`}>{l.statut}</span></td>
                <td className="num">{l.quantite == null ? '—' : `${quantite(l.quantite)} ${l.unite}`}</td>
                <td><small>{l.donnees_lues}</small></td>
                <td><small>{l.manque}</small></td>
                <td><small>{l.action}</small></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {a.note && <p className="muted"><small>{a.note}</small></p>}
      <details className="carte">
        <summary><strong>Rapport texte</strong> <span className="muted">(à envoyer au BET)</span></summary>
        <div className="barre-actions">
          <button className="btn btn-petit" onClick={copier}>{copie ? 'Copié ✓' : 'Copier'}</button>
          <button className="btn btn-petit" onClick={enregistrer}>Télécharger .txt</button>
        </div>
        <pre className="rapport">{a.texte}</pre>
      </details>
    </div>
  )
}
