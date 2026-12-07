import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { deposerFichiers, envoyer, get, televerserDirect } from '../api'
import { date, LIBELLES_STATUT, quantite, taille } from '../format'
import type { Analyse, DocumentPlan, ResultatAnalyse, Sante } from '../types'
import { Attention, Corbeille, Croix, Eclair, Oeil, Plan, Regle, Tableau, Televerser } from './Icones'
import PageViewer from './PageViewer'
import { EnTeteSection } from './Ui'

const ACCEPT = '.pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp'
const actif = (a: Analyse | null | undefined) => !!a && (a.statut === 'en_attente' || a.statut === 'en_cours')

export default function PlansAnalyse({ projetId }: { projetId: number }) {
  const qc = useQueryClient()
  const entree = useRef<HTMLInputElement>(null)
  const [survol, setSurvol] = useState(false)
  const [vue, setVue] = useState<{ doc: DocumentPlan; page: number } | null>(null)

  const documents = useQuery({ queryKey: ['documents', projetId], queryFn: () => get<DocumentPlan[]>(`/projets/${projetId}/documents`) })
  const analyse = useQuery({
    queryKey: ['analyse-derniere', projetId],
    queryFn: () => get<Analyse | null>(`/projets/${projetId}/analyses/derniere`),
    refetchInterval: (q) => (actif(q.state.data) ? 1000 : false),
  })
  const resultat = useQuery({
    queryKey: ['resultat', projetId],
    queryFn: () => get<ResultatAnalyse | null>(`/projets/${projetId}/analyse`),
  })

  // Quand une analyse se termine : on rafraîchit tout ce qui en dépend.
  const statutPrecedent = useRef<string | undefined>(undefined)
  useEffect(() => {
    const s = analyse.data?.statut
    if (statutPrecedent.current && statutPrecedent.current !== s && !actif(analyse.data)) {
      for (const k of ['resultat', 'metre', 'dqe', 'audit', 'projet']) qc.invalidateQueries({ queryKey: [k, projetId] })
      qc.invalidateQueries({ queryKey: ['projets'] })
    }
    statutPrecedent.current = s
  }, [analyse.data, projetId, qc])

  const sante = useQuery({ queryKey: ['sante'], queryFn: () => get<Sante>('/sante'), staleTime: Infinity })
  const [envoi, setEnvoi] = useState<{ titre: string; pct: number; detail: string } | null>(null)
  const deposer = useMutation({
    mutationFn: async (fichiers: File[]) => {
      const s: Sante = sante.data ?? (await get<Sante>('/sante'))
      const trop = fichiers.find((f) => f.size > s.taille_max_mo * 1024 * 1024)
      if (trop) throw new Error(`« ${trop.name} » dépasse ${s.taille_max_mo} Mo.`)
      if (!s.televersement_direct) return deposerFichiers<DocumentPlan[]>(`/projets/${projetId}/documents`, fichiers)
      // Supabase : un fichier après l'autre, envoyé directement au stockage.
      for (const [i, f] of fichiers.entries()) {
        const n = fichiers.length > 1 ? `${i + 1}/${fichiers.length} ` : ''
        setEnvoi({ titre: `Envoi ${n}: ${f.name}`, pct: 0, detail: 'Préparation…' })
        await televerserDirect<DocumentPlan>(projetId, f, (p) => {
          if (p.etape === 'controle') {
            setEnvoi({ titre: `Envoi ${n}: ${f.name}`, pct: 100, detail: 'Fichier reçu — vérification du plan…' })
            return
          }
          const reste = p.debit > 0 ? Math.round((p.total - p.envoye) / p.debit) : null
          setEnvoi({
            titre: `Envoi ${n}: ${f.name}`,
            pct: Math.round((100 * p.envoye) / p.total),
            detail: `${taille(p.envoye)} / ${taille(p.total)} — ${taille(p.debit)}/s` +
              (reste != null && reste > 0 ? ` — encore ${reste < 60 ? `${reste} s` : `${Math.ceil(reste / 60)} min`}` : ''),
          })
        })
        qc.invalidateQueries({ queryKey: ['documents', projetId] })
      }
    },
    onSettled: () => {
      setEnvoi(null)
      qc.invalidateQueries({ queryKey: ['documents', projetId] })
      qc.invalidateQueries({ queryKey: ['projets'] })
    },
  })
  // Avertit avant de quitter la page pendant un envoi (il serait interrompu).
  useEffect(() => {
    if (!deposer.isPending) return
    const h = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener('beforeunload', h)
    return () => window.removeEventListener('beforeunload', h)
  }, [deposer.isPending])

  const supprimerDoc = useMutation({
    mutationFn: (docId: number) => envoyer<null>('DELETE', `/documents/${docId}`),
    onSuccess: (_r, docId) => {
      if (vue?.doc.id === docId) setVue(null)
      qc.invalidateQueries({ queryKey: ['documents', projetId] })
      qc.invalidateQueries({ queryKey: ['projets'] })
    },
  })
  const lancer = useMutation({
    mutationFn: () => envoyer<Analyse>('POST', `/projets/${projetId}/analyses`),
    onSuccess: (a) => {
      qc.setQueryData(['analyse-derniere', projetId], a)
      qc.invalidateQueries({ queryKey: ['abonnement'] })
    },
  })
  const annuler = useMutation({
    mutationFn: (aid: number) => envoyer<Analyse>('POST', `/projets/${projetId}/analyses/${aid}/annuler`),
    onSuccess: (a) => qc.setQueryData(['analyse-derniere', projetId], a),
  })

  function choisir(liste: FileList | null) {
    const f = Array.from(liste ?? [])
    if (f.length) deposer.mutate(f)
  }

  const a = analyse.data
  const enCours = actif(a)
  const docs = documents.data ?? []
  const r = resultat.data
  const pct = a && a.pages_total ? Math.round((100 * a.pages_traitees) / a.pages_total) : 0
  const erreur = deposer.error || supprimerDoc.error || lancer.error || annuler.error

  return (
    <div className="pile">
      <div
        className={`depot ${survol ? 'survol' : ''} ${deposer.isPending ? 'occupe' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setSurvol(true) }}
        onDragLeave={() => setSurvol(false)}
        onDrop={(e) => { e.preventDefault(); setSurvol(false); if (!deposer.isPending) choisir(e.dataTransfer.files) }}
        onClick={() => { if (!deposer.isPending) entree.current?.click() }}
      >
        <input ref={entree} type="file" multiple accept={ACCEPT} hidden onChange={(e) => { choisir(e.target.files); e.target.value = '' }} />
        <span className="depot-icone"><Televerser taille={30} /></span>
        <strong>{deposer.isPending ? envoi?.titre ?? 'Envoi en cours…' : 'Déposez les plans BET ici'}</strong>
        {deposer.isPending && envoi && (
          <div className="envoi">
            <div className="progression" aria-label={`${envoi.pct} %`}>
              <div style={{ width: `${envoi.pct}%` }} />
              <span>{envoi.pct} %</span>
            </div>
            <small className="muted">{envoi.detail}</small>
            <small className="muted">Ne fermez pas la page pendant l'envoi.</small>
          </div>
        )}
        <span className="muted">
          ou cliquez pour choisir — PDF (vectoriel ou scanné), PNG, JPG, TIFF
          {sante.data && ` — ${sante.data.taille_max_mo} Mo maximum par fichier`}
        </span>
        {sante.data && !sante.data.ocr_disponible && (
          <small className="texte-alerte">Lecture des plans scannés indisponible sur ce serveur (pas d'OCR) : utilisez des PDF vectoriels.</small>
        )}
      </div>
      {erreur && <div className="alerte alerte-erreur">{(erreur as Error).message}</div>}

      {docs.length > 0 && (
        <div className="carte">
          <EnTeteSection icone={<Plan />} titre={`Plans du projet (${docs.length})`}
            sousTitre={`${docs.reduce((s, d) => s + d.nb_pages, 0)} page(s) au total`} />
          <div className="defilement">
            <table className="tableau">
              <thead><tr><th>Plan</th><th className="num">Pages</th><th className="num">Taille</th><th>Déposé le</th><th></th></tr></thead>
              <tbody>
                {docs.map((d) => (
                  <tr key={d.id}>
                    <td><span className="nom-fichier"><Plan taille={18} />{d.nom}</span></td>
                    <td className="num">{d.nb_pages}</td>
                    <td className="num">{taille(d.taille)}</td>
                    <td>{date(d.cree_le)}</td>
                    <td className="actions">
                      <button className="btn btn-petit" onClick={() => setVue({ doc: d, page: 1 })}><Oeil taille={16} />Voir</button>
                      <button className="btn btn-petit btn-danger" disabled={enCours || supprimerDoc.isPending} title="Retirer ce plan du projet"
                        onClick={() => { if (confirm(`Retirer « ${d.nom} » ?`)) supprimerDoc.mutate(d.id) }}><Corbeille taille={16} />Retirer</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="carte carte-analyse">
        <div className="ligne-analyse">
          <EnTeteSection icone={<Eclair />} titre="Analyse automatique des plans"
            sousTitre={a ? (
              <>
                <span className={`badge badge-${a.statut}`}>{LIBELLES_STATUT[a.statut]}</span>{' '}
                {a.message} {a.termine_le && `— ${date(a.termine_le)}`}
              </>
            ) : 'Aucune analyse lancée. Elle lit les nomenclatures, compte les repères et relève les quantités écrites.'} />
          {enCours ? (
            <button className="btn" disabled={annuler.isPending} onClick={() => annuler.mutate(a!.id)}><Croix taille={18} />Annuler</button>
          ) : (
            <button className="btn btn-orange" disabled={!docs.length || lancer.isPending} onClick={() => lancer.mutate()}>
              <Eclair taille={18} />{a ? "Relancer l'analyse" : "Lancer l'analyse"}
            </button>
          )}
        </div>
        {enCours && (
          <div className="progression" aria-label={`${pct} %`}>
            <div style={{ width: `${pct}%` }} />
            <span>{a!.pages_traitees} / {a!.pages_total || '?'} pages</span>
          </div>
        )}
      </div>

      {vue && (
        <PageViewer doc={vue.doc} page={vue.page} onPage={(page) => setVue({ ...vue, page })} onFermer={() => setVue(null)} />
      )}

      {r && <Resultats r={r} docs={docs} ouvrir={(doc, page) => setVue({ doc, page })} />}
    </div>
  )
}

function Resultats({ r, docs, ouvrir }: { r: ResultatAnalyse; docs: DocumentPlan[]; ouvrir: (d: DocumentPlan, p: number) => void }) {
  const lien = (fichier: string, page: number) => {
    const d = docs.find((x) => x.nom === fichier)
    return d ? <button className="btn-lien" onClick={() => ouvrir(d, page)}>{fichier} p.{page}</button> : `${fichier} p.${page}`
  }
  return (
    <>
      {!r.ocr_disponible && (
        <div className="alerte">OCR (Tesseract) non installé sur le serveur : les plans scannés ne peuvent pas être lus.</div>
      )}
      <div className="carte">
        <EnTeteSection icone={<Plan />} titre={`Pages lues (${r.pages.length})`} sousTitre="Type de chaque page, mode de lecture et repères trouvés" />
        <div className="defilement">
          <table className="tableau">
            <thead><tr><th>Page</th><th>Type</th><th>Lecture</th><th>Repères</th><th>Avertissement</th></tr></thead>
            <tbody>
              {r.pages.map((p, i) => (
                <tr key={i}>
                  <td>{lien(p.fichier, p.page)}</td><td>{p.type}</td><td><span className="badge">{p.lecture}</span></td><td>{p.reperes}</td>
                  <td>{p.avertissement && <span className="texte-alerte avec-icone"><Attention taille={16} />{p.avertissement}</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="carte">
        <EnTeteSection icone={<Regle />} titre={`Semelles lues (${r.semelles.length})`}
          sousTitre="Comptages indicatifs : reprenez-les dans l'étape « Métré assisté » et vérifiez-les." />
        {r.semelles.length === 0 ? <p className="muted">Aucune nomenclature de semelles trouvée.</p> : (
          <div className="defilement">
            <table className="tableau">
              <thead><tr><th>Repère</th><th className="num">A (m)</th><th className="num">B (m)</th><th className="num">H (m)</th><th className="num">Nombre</th><th className="num">Volume (m³)</th><th>Statut</th><th>Source</th></tr></thead>
              <tbody>
                {r.semelles.map((s, i) => (
                  <tr key={i}>
                    <td><span className="repere">{s.repere}</span></td>
                    <td className="num">{quantite(s.a)}</td><td className="num">{quantite(s.b)}</td><td className="num">{quantite(s.h)}</td>
                    <td className="num">{s.nombre ?? (s.comptage_graphique != null ? `${s.comptage_graphique} (${s.comptage_lecture === 'OCR' ? 'compté sur scan, à confirmer' : 'compté'})` : '—')}</td>
                    <td className="num">{quantite(s.volume_total ?? s.volume_indicatif)}</td>
                    <td><small>{s.statut}</small></td>
                    <td><small>{s.source}</small></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {r.quantites_lues.length > 0 && (
        <div className="carte">
          <EnTeteSection icone={<Tableau />} titre="Quantités écrites sur les plans" sousTitre="Relevées telles quelles, avec la page où elles figurent" />
          <div className="defilement">
            <table className="tableau">
              <thead><tr><th>Poste</th><th className="num">Quantité</th><th>Source</th><th>Preuve</th></tr></thead>
              <tbody>
                {r.quantites_lues.map((q, i) => (
                  <tr key={i}>
                    <td>{q.poste}</td><td className="num">{quantite(q.quantite)} {q.unite}</td>
                    <td>{lien(q.fichier, q.page)}</td><td><small>{q.preuve}</small></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {r.indices.length > 0 && (
        <details className="carte">
          <summary><strong>Indices relevés (non métrés)</strong> <span className="badge">{r.indices.length}</span></summary>
          <div className="defilement">
            <table className="tableau">
              <thead><tr><th>Page</th><th>Nature</th><th>Notations</th></tr></thead>
              <tbody>
                {r.indices.map((x, i) => (
                  <tr key={i}><td>{lien(x.fichier, x.page)}</td><td>{x.nature}</td><td><small>{x.notations}</small></td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </>
  )
}
