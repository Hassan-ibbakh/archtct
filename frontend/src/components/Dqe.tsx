import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { get, telecharger } from '../api'
import { dh, quantite } from '../format'
import type { Dqe } from '../types'
import { Attention, Coche, Etiquette, FichierExcel, Regle, Tableau } from './Icones'
import { Chargement, EnTeteSection } from './Ui'

const MODES: Record<string, string> = { analyse: 'Lu sur plans', assiste: 'Métré assisté', sans_objet: 'Sans objet', '': '' }

export default function DqeVue({ projetId, nomProjet }: { projetId: number; nomProjet: string }) {
  const dqe = useQuery({ queryKey: ['dqe', projetId], queryFn: () => get<Dqe>(`/projets/${projetId}/dqe`) })
  const [export_, setExport] = useState<{ enCours: boolean; erreur: string }>({ enCours: false, erreur: '' })

  async function exporter() {
    setExport({ enCours: true, erreur: '' })
    try {
      await telecharger(`/projets/${projetId}/export.xlsx`, `Metre_DQE_${nomProjet}.xlsx`)
      setExport({ enCours: false, erreur: '' })
    } catch (e) {
      setExport({ enCours: false, erreur: (e as Error).message })
    }
  }

  if (dqe.isLoading) return <Chargement texte="Calcul du DQE…" />
  if (dqe.error || !dqe.data) return <div className="alerte alerte-erreur">{(dqe.error as Error)?.message}</div>
  const { lignes, resume } = dqe.data

  return (
    <div className="pile">
      <div className="indicateurs">
        <div className="indicateur"><span className="indicateur-icone"><Regle /></span><div><span>Postes quantifiés</span><strong>{resume.n_quantites} / {resume.n_postes}</strong></div></div>
        <div className="indicateur"><span className="indicateur-icone"><Etiquette /></span><div><span>Postes chiffrés</span><strong>{resume.n_chiffres} / {resume.n_postes}</strong></div></div>
        <div className="indicateur"><span className="indicateur-icone"><Tableau /></span><div><span>Sous-total HT (postes chiffrés)</span><strong>{dh(resume.sous_total)}</strong></div></div>
        <div className={`indicateur indicateur-total ${resume.complet ? 'ok' : 'attention'}`}>
          <span className="indicateur-icone">{resume.complet ? <Coche /> : <Attention />}</span>
          <div><span>Total du projet HT</span><strong>{resume.complet ? dh(resume.total_si_complet) : 'Incomplet'}</strong></div>
        </div>
      </div>
      {!resume.complet && (
        <div className="alerte">
          Le total du projet n'est pas affiché tant que des postes manquent : un total partiel ne doit pas être présenté comme le prix du projet.
          {resume.sans_quantite.length > 0 && <div><strong>Sans quantité :</strong> {resume.sans_quantite.join(', ')}</div>}
          {resume.sans_pu.length > 0 && <div><strong>Sans prix unitaire :</strong> {resume.sans_pu.join(', ')} → étape « Prix (BPU) »</div>}
        </div>
      )}
      <div className="carte">
      <EnTeteSection icone={<Tableau />} titre="Détail quantitatif et estimatif"
        sousTitre="Export : classeur avec formules (récapitulatif, DQE, détail du métré et audit).">
        <button className="btn btn-orange" disabled={export_.enCours} onClick={exporter}>
          <FichierExcel taille={18} />{export_.enCours ? 'Préparation…' : 'Exporter le dossier Excel'}
        </button>
      </EnTeteSection>
      {export_.erreur && <div className="alerte alerte-erreur">{export_.erreur}</div>}
      <div className="defilement">
        <table className="tableau colonne-libelle">
          <thead>
            <tr><th>Désignation</th><th>Unité</th><th className="num">Quantité</th><th className="num">PU (DH HT)</th><th className="num">Montant (DH HT)</th><th>Origine</th><th>État</th></tr>
          </thead>
          <tbody>
            {lignes.map((l) => (
              <tr key={l.designation} className={l.mode === 'sans_objet' ? 'attenue' : ''}>
                <td>{l.designation}</td>
                <td>{l.unite}</td>
                <td className="num">{quantite(l.quantite)}</td>
                <td className="num">{l.prix_unitaire == null ? '—' : dh(l.prix_unitaire)}</td>
                <td className="num"><strong>{l.montant == null ? '—' : dh(l.montant)}</strong></td>
                <td>{l.mode ? <span className={`badge badge-mode-${l.mode}`}>{MODES[l.mode] ?? l.mode}</span> : ''}</td>
                <td><small>{l.etat}</small></td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr><td colSpan={4}>Sous-total des postes chiffrés</td><td className="num"><strong>{dh(resume.sous_total)}</strong></td><td colSpan={2}></td></tr>
          </tfoot>
        </table>
      </div>
      </div>
    </div>
  )
}
