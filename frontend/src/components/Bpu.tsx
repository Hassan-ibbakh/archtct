import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { envoyer, get } from '../api'
import { useReferentiel } from '../referentiel'

type Prix = Record<string, number | null>

const versTexte = (p: Prix) => Object.fromEntries(Object.entries(p).map(([k, v]) => [k, v == null ? '' : String(v).replace('.', ',')]))
const lire = (t: string) => {
  const s = t.replace(/[\s ]/g, '').replace(',', '.')
  if (!s) return null
  const n = Number(s)
  return Number.isFinite(n) && n >= 0 ? n : NaN
}

/** Bordereau des prix unitaires de l'entreprise (DH HT), commun à tous ses projets. */
export default function Bpu() {
  const qc = useQueryClient()
  const ref = useReferentiel()
  const bpu = useQuery({ queryKey: ['bpu'], queryFn: () => get<{ prix: Prix }>('/bpu') })
  const [saisie, setSaisie] = useState<Record<string, string> | null>(null)
  const [ok, setOk] = useState(false)
  const enregistrer = useMutation({
    mutationFn: (prix: Prix) => envoyer<{ prix: Prix }>('PUT', '/bpu', { prix }),
    onSuccess: (r) => {
      qc.setQueryData(['bpu'], r)
      qc.invalidateQueries({ queryKey: ['dqe'] })
      qc.invalidateQueries({ queryKey: ['audit'] })
      setSaisie(null)
      setOk(true)
    },
  })

  if (bpu.isLoading || ref.isLoading) return <p className="muted">Chargement…</p>
  if (bpu.error || ref.error) return <div className="alerte alerte-erreur">{((bpu.error || ref.error) as Error).message}</div>
  const valeurs = saisie ?? versTexte(bpu.data?.prix ?? {})
  const lus = Object.fromEntries(Object.entries(valeurs).map(([k, v]) => [k, lire(v)]))
  const invalide = Object.values(lus).some((v) => Number.isNaN(v))

  return (
    <div className="pile etroit">
      <p className="muted">Prix unitaires hors taxes de votre entreprise, en dirhams. Ils servent au DQE de tous vos projets. Laissez vide un prix inconnu : le poste restera « sans PU » au lieu d'être chiffré à zéro.</p>
      <table className="tableau">
        <thead><tr><th>Poste</th><th>Unité</th><th className="num">Prix unitaire (DH HT)</th></tr></thead>
        <tbody>
          {ref.data!.postes.map((p) => {
            const v = valeurs[p.nom] ?? ''
            return (
              <tr key={p.nom}>
                <td>{p.nom}</td>
                <td>{p.unite}</td>
                <td>
                  <input className={`num ${Number.isNaN(lus[p.nom]) ? 'invalide' : ''}`} inputMode="decimal" value={v} placeholder="—"
                    onChange={(e) => { setOk(false); setSaisie({ ...valeurs, [p.nom]: e.target.value }) }} />
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <div className="barre-actions">
        <button className="btn btn-primaire" disabled={!saisie || invalide || enregistrer.isPending}
          onClick={() => enregistrer.mutate(Object.fromEntries(Object.entries(lus).filter(([, v]) => v != null)) as Prix)}>
          Enregistrer les prix
        </button>
        {saisie && <button className="btn" onClick={() => setSaisie(null)}>Annuler</button>}
        {invalide && <span className="texte-alerte">Un prix doit être un nombre positif (ex. 1 250,50).</span>}
        {ok && !saisie && <span className="texte-ok">Prix enregistrés.</span>}
      </div>
      {enregistrer.error && <div className="alerte alerte-erreur">{(enregistrer.error as Error).message}</div>}
    </div>
  )
}
