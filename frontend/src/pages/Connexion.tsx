import { useState, type FormEvent } from 'react'
import { useAuth } from '../auth'

export default function Connexion() {
  const { connexion, inscription } = useAuth()
  const [mode, setMode] = useState<'connexion' | 'inscription'>('connexion')
  const [champs, setChamps] = useState({ email: '', mot_de_passe: '', nom: '', entreprise: '' })
  const [erreur, setErreur] = useState('')
  const [envoi, setEnvoi] = useState(false)
  const maj = (k: keyof typeof champs) => (e: { target: { value: string } }) => setChamps({ ...champs, [k]: e.target.value })

  async function valider(e: FormEvent) {
    e.preventDefault()
    setErreur('')
    setEnvoi(true)
    try {
      if (mode === 'connexion') await connexion(champs.email, champs.mot_de_passe)
      else await inscription(champs)
    } catch (err) {
      setErreur((err as Error).message)
    } finally {
      setEnvoi(false)
    }
  }

  return (
    <div className="page-connexion">
      <section className="connexion-intro">
        <span className="logo grand" aria-hidden>▦</span>
        <h1>Agent IA – Métré du gros œuvre</h1>
        <p>Lecture des plans BET, métré assisté des 13 postes et DQE en dirhams.</p>
        <ul>
          <li>Chaque quantité a sa formule, jusqu'à l'export Excel.</li>
          <li>Aucune valeur inventée : une donnée manquante est signalée.</li>
          <li>Audit des pièces à demander au BET.</li>
        </ul>
      </section>
      <form className="carte connexion-form" onSubmit={valider}>
        <h2>{mode === 'connexion' ? 'Connexion' : 'Créer un compte entreprise'}</h2>
        {mode === 'inscription' && (
          <>
            <label>Entreprise<input required value={champs.entreprise} onChange={maj('entreprise')} autoComplete="organization" /></label>
            <label>Votre nom<input required value={champs.nom} onChange={maj('nom')} autoComplete="name" /></label>
          </>
        )}
        <label>E-mail<input required type="email" value={champs.email} onChange={maj('email')} autoComplete="email" /></label>
        <label>
          Mot de passe
          <input required type="password" minLength={mode === 'inscription' ? 8 : undefined} value={champs.mot_de_passe}
            onChange={maj('mot_de_passe')} autoComplete={mode === 'connexion' ? 'current-password' : 'new-password'} />
        </label>
        {mode === 'inscription' && <small className="muted">8 caractères minimum.</small>}
        {erreur && <div className="alerte alerte-erreur">{erreur}</div>}
        <button className="btn btn-primaire" disabled={envoi}>
          {envoi ? 'Veuillez patienter…' : mode === 'connexion' ? 'Se connecter' : 'Créer le compte'}
        </button>
        <button type="button" className="btn btn-lien" onClick={() => { setMode(mode === 'connexion' ? 'inscription' : 'connexion'); setErreur('') }}>
          {mode === 'connexion' ? 'Pas encore de compte ? Créer un compte entreprise' : 'Déjà un compte ? Se connecter'}
        </button>
      </form>
    </div>
  )
}
