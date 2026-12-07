import type { ClipboardEvent } from 'react'
import type { Colonne, Ligne } from '../types'
import { Coche, Corbeille, Plus } from './Icones'

const NUMERIQUE = /^-?\d+([.,]\d+)?$/
const ENTIER = /^\d+$/

/** Une valeur saisie est-elle acceptable pour le type de colonne du moteur ? */
export function valeurValide(type: string, v: string): boolean {
  const t = v.replace(/[\s ]/g, '')
  if (!t) return true
  if (type === 'int') return ENTIER.test(t)
  if (type === 'num' || type === 'num0') return NUMERIQUE.test(t) && Number(t.replace(',', '.')) >= 0
  return true
}

interface Props {
  colonnes: Colonne[]
  lignes: Ligne[]
  onChange: (lignes: Ligne[]) => void
  erreurs?: Record<number, string>
}

/** Tableau de saisie : une ligne par ouvrage. Coller depuis Excel remplit plusieurs cellules d'un coup. */
export default function TableEditable({ colonnes, lignes, onChange, erreurs = {} }: Props) {
  const vide = (): Ligne => Object.fromEntries(colonnes.map((c) => [c.cle, '']))

  function maj(i: number, cle: string, v: string) {
    onChange(lignes.map((l, j) => (j === i ? { ...l, [cle]: v } : l)))
  }

  function coller(e: ClipboardEvent<HTMLElement>, i: number, c: number) {
    const texte = e.clipboardData.getData('text/plain')
    if (!/[\t\n]/.test(texte)) return // collage simple : comportement normal
    e.preventDefault()
    const rangs = texte.replace(/\r/g, '').split('\n')
    if (rangs.at(-1) === '') rangs.pop()
    const copie = lignes.map((l) => ({ ...l }))
    rangs.forEach((rang, di) => {
      const cible = i + di
      while (copie.length <= cible) copie.push(vide())
      rang.split('\t').forEach((cell, dc) => {
        const col = colonnes[c + dc]
        if (col) copie[cible][col.cle] = cell.trim()
      })
    })
    onChange(copie)
  }

  return (
    <div className="defilement">
      <table className="tableau saisie">
        <thead>
          <tr>
            <th className="col-num">#</th>
            {colonnes.map((c) => <th key={c.cle}>{c.libelle}</th>)}
            <th></th>
          </tr>
        </thead>
        <tbody>
          {lignes.map((l, i) => (
            <tr key={i} className={erreurs[i + 1] ? 'ligne-erreur' : ''} title={erreurs[i + 1]}>
              <td className="col-num">{i + 1}</td>
              {colonnes.map((c, ci) => {
                const v = l[c.cle] ?? ''
                if (c.type.startsWith('choix:')) {
                  const choix = c.type.slice(6).split('|')
                  return (
                    <td key={c.cle}>
                      <select value={v} onChange={(e) => maj(i, c.cle, e.target.value)}>
                        <option value=""></option>
                        {choix.map((o) => <option key={o}>{o}</option>)}
                      </select>
                    </td>
                  )
                }
                const num = c.type !== 'txt'
                // Nombre compté par OCR sur un plan scanné : proposé, jamais compté sans confirmation.
                const propose = c.cle === 'nombre' && !v.trim() ? (l.nombre_lu ?? '') : ''
                return (
                  <td key={c.cle}>
                    <input
                      value={v}
                      inputMode={num ? 'decimal' : undefined}
                      className={`${num ? 'num' : ''} ${valeurValide(c.type, v) ? '' : 'invalide'} ${propose ? 'a-confirmer' : ''}`}
                      placeholder={propose ? `lu : ${propose} ?` : c.type === 'num0' ? '0' : ''}
                      title={propose ? `Compté sur le plan scanné : ${propose}. Vérifiez sur le plan, puis confirmez ou saisissez le bon nombre.` : undefined}
                      onChange={(e) => maj(i, c.cle, e.target.value)}
                      onPaste={(e) => coller(e, i, ci)}
                    />
                    {propose && (
                      <button className="btn btn-petit btn-confirmer" title="Je l'ai vérifié sur le plan" onClick={() => maj(i, c.cle, propose)}>
                        <Coche taille={14} />Confirmer {propose}
                      </button>
                    )}
                  </td>
                )
              })}
              <td>
                <button className="btn btn-petit btn-icone" title="Supprimer la ligne" aria-label={`Supprimer la ligne ${i + 1}`}
                  onClick={() => onChange(lignes.filter((_, j) => j !== i))}><Corbeille taille={16} /></button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <button className="btn btn-petit btn-ajout" onClick={() => onChange([...lignes, vide()])}><Plus taille={16} />Ajouter une ligne</button>
    </div>
  )
}
