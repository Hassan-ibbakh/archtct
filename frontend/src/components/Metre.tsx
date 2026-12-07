import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { envoyer, get } from '../api'
import { quantite } from '../format'
import { useReferentiel } from '../referentiel'
import type { DonneesMetre, Ligne, ReponseMetre } from '../types'
import { Attention, Coche, Info, Regle, Telecharger } from './Icones'
import TableEditable from './TableEditable'
import { Chargement, EnTeteSection } from './Ui'

export default function Metre({ projetId }: { projetId: number }) {
  const qc = useQueryClient()
  const ref = useReferentiel()
  const metre = useQuery({ queryKey: ['metre', projetId], queryFn: () => get<ReponseMetre>(`/projets/${projetId}/metre`) })
  const [brouillon, setBrouillon] = useState<DonneesMetre | null>(null)
  const [info, setInfo] = useState('')
  const modifie = brouillon !== null

  // Avertit avant de quitter la page avec des saisies non enregistrées.
  useEffect(() => {
    if (!modifie) return
    const h = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener('beforeunload', h)
    return () => window.removeEventListener('beforeunload', h)
  }, [modifie])

  const appliquer = (r: ReponseMetre) => {
    qc.setQueryData<ReponseMetre>(['metre', projetId], (old) => ({ ...old, ...r, indices: old?.indices ?? r.indices }))
    qc.invalidateQueries({ queryKey: ['dqe', projetId] })
    qc.invalidateQueries({ queryKey: ['audit', projetId] })
    setBrouillon(null)
  }
  const enregistrer = useMutation({
    mutationFn: (d: DonneesMetre) => envoyer<ReponseMetre>('PUT', `/projets/${projetId}/metre`, { donnees: d }),
    onSuccess: (r) => { appliquer(r); setInfo('Métré enregistré et recalculé.') },
  })
  const reprendre = useMutation({
    mutationFn: () => envoyer<ReponseMetre>('POST', `/projets/${projetId}/metre/reprendre-semelles`),
    onSuccess: (r) => {
      appliquer(r)
      setInfo(r.ajoutees ? `${r.ajoutees} semelle(s) reprise(s) depuis l'analyse — vérifiez les nombres et dimensions.` : 'Aucune nouvelle semelle à reprendre (repères déjà saisis ou aucune analyse terminée).')
    },
  })

  const donnees = brouillon ?? metre.data?.donnees
  const calcul = metre.data?.calcul
  const erreursParCategorie = useMemo(() => {
    const m: Record<string, Record<number, string>> = {}
    for (const e of calcul?.erreurs ?? []) (m[e.categorie] ??= {})[e.ligne] = e.message
    return m
  }, [calcul])

  if (metre.isLoading || ref.isLoading) return <Chargement texte="Chargement du métré…" />
  if (metre.error || ref.error) return <div className="alerte alerte-erreur">{((metre.error || ref.error) as Error).message}</div>
  if (!donnees || !calcul || !ref.data) return null
  const { categories, parametres, postes } = ref.data
  const indices = metre.data?.indices ?? {}

  const changer = (patch: Partial<DonneesMetre>) => { setInfo(''); setBrouillon({ ...donnees, ...patch }) }
  const basculerSansObjet = (poste: string) =>
    changer({ sans_objet: donnees.sans_objet.includes(poste) ? donnees.sans_objet.filter((p) => p !== poste) : [...donnees.sans_objet, poste] })

  return (
    <div className="pile">
      <div className="barre-actions collante">
        <button className="btn btn-primaire" disabled={!modifie || enregistrer.isPending} onClick={() => enregistrer.mutate(donnees)}>
          <Coche taille={18} />{enregistrer.isPending ? 'Enregistrement…' : 'Enregistrer et recalculer'}
        </button>
        <button className="btn" disabled={!modifie} onClick={() => { setBrouillon(null); setInfo('') }}>Annuler les modifications</button>
        <button className="btn" disabled={modifie || reprendre.isPending} title={modifie ? "Enregistrez d'abord vos saisies" : ''} onClick={() => reprendre.mutate()}>
          <Telecharger taille={18} />Reprendre les semelles lues sur les plans
        </button>
        {modifie && <span className="statut statut-attention"><Attention taille={16} />Modifications non enregistrées</span>}
        {info && !modifie && <span className="statut statut-ok"><Coche taille={16} />{info}</span>}
      </div>
      {(enregistrer.error || reprendre.error) && <div className="alerte alerte-erreur">{((enregistrer.error || reprendre.error) as Error).message}</div>}

      <div className="carte">
        <EnTeteSection icone={<Regle />} titre="Résultat du métré"
          sousTitre={modifie ? 'Dernier calcul enregistré : enregistrez pour mettre à jour' : 'Quantité de chaque poste et données manquantes'} />
        <div className="defilement">
        <table className="tableau">
          <thead><tr><th>Poste</th><th className="num">Quantité</th><th>Lignes</th><th>État / données manquantes</th></tr></thead>
          <tbody>
            {postes.map((p) => {
              const r = calcul.postes[p.nom]
              const so = donnees.sans_objet.includes(p.nom)
              return (
                <tr key={p.nom} className={so ? 'attenue' : ''}>
                  <td>{p.nom}</td>
                  <td className="num">{so ? 'sans objet' : r?.quantite != null ? `${quantite(r.quantite)} ${p.unite}` : '—'}</td>
                  <td>{r?.lignes || ''}</td>
                  <td><small>{[r?.etat, ...(r?.manque ?? [])].filter(Boolean).join(' · ')}</small></td>
                </tr>
              )
            })}
          </tbody>
        </table>
        </div>
        {calcul.erreurs.length > 0 && (
          <div className="alerte alerte-erreur">
            <strong>{calcul.erreurs.length} ligne(s) ignorée(s) :</strong>
            <ul>{calcul.erreurs.map((e, i) => <li key={i}>{e.categorie}, ligne {e.ligne} : {e.message}</li>)}</ul>
          </div>
        )}
        {calcul.detail.length > 0 && (
          <details>
            <summary>Détail des calculs ({calcul.detail.length} lignes)</summary>
            <table className="tableau">
              <thead><tr><th>Poste</th><th>Ouvrage</th><th>Formule</th><th className="num">Quantité</th></tr></thead>
              <tbody>
                {calcul.detail.map((d, i) => (
                  <tr key={i}><td><small>{d.poste}</small></td><td>{d.designation || `${d.categorie} l.${d.ligne}`}</td>
                    <td><code>{d.formule}</code></td><td className="num">{quantite(d.quantite)} {d.unite}</td></tr>
                ))}
              </tbody>
            </table>
          </details>
        )}
      </div>

      <details className="carte" open={Object.keys(donnees.parametres).length === 0}>
        <summary><strong>Paramètres du chantier</strong> <span className="muted">(fouilles, béton de propreté, coffrage, ratios d'acier)</span></summary>
        <div className="grille-params">
          {parametres.map((p) => {
            const v = donnees.parametres[p.cle] ?? ''
            const maj = (val: string) => changer({ parametres: { ...donnees.parametres, [p.cle]: val } })
            return (
              <label key={p.cle}>
                {p.libelle}
                {p.type === 'bool' ? (
                  <select value={v} onChange={(e) => maj(e.target.value)}>
                    <option value="">(non renseigné)</option><option value="oui">oui</option><option value="non">non</option>
                  </select>
                ) : (
                  <input value={v} inputMode="decimal" placeholder={p.exemple} onChange={(e) => maj(e.target.value)} />
                )}
              </label>
            )
          })}
        </div>
      </details>

      <details className="carte">
        <summary><strong>Postes sans objet</strong> <span className="muted">(ouvrage absent du projet : ne bloque pas le total)</span></summary>
        <div className="grille-cases">
          {postes.map((p) => (
            <label key={p.nom} className="case">
              <input type="checkbox" checked={donnees.sans_objet.includes(p.nom)} onChange={() => basculerSansObjet(p.nom)} /> {p.nom}
            </label>
          ))}
        </div>
      </details>

      {categories.map((c) => {
        const lignes = (donnees[c.cle] as Ligne[] | undefined) ?? []
        return (
          <details key={c.cle} className="carte" open={lignes.length > 0}>
            <summary>
              <strong>{c.titre}</strong> <span className="muted">→ {c.poste}</span>
              {lignes.length > 0 && <span className="badge">{lignes.length}</span>}
            </summary>
            <p className="muted"><small>{c.aide}</small></p>
            {indices[c.cle] && <p className="indice"><Info taille={16} /><small>Lu sur les plans : {indices[c.cle]}</small></p>}
            {(() => {
              const n = lignes.filter((l) => l.nombre_lu && !(l.nombre ?? '').trim()).length
              return n > 0 && (
                <div className="alerte">
                  {n} nombre(s) compté(s) sur un plan scanné à confirmer. La lecture d'un scan peut oublier ou ajouter un
                  repère : vérifiez chaque nombre sur le plan, puis cliquez « Confirmer » ou saisissez le bon nombre.
                  Ces lignes n'entrent pas dans le calcul tant qu'elles ne sont pas confirmées.
                </div>
              )
            })()}
            <TableEditable colonnes={c.colonnes} lignes={lignes} erreurs={erreursParCategorie[c.titre] ?? erreursParCategorie[c.cle]}
              onChange={(l) => changer({ [c.cle]: l })} />
          </details>
        )
      })}
    </div>
  )
}
