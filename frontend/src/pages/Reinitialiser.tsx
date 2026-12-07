import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../auth'
import { Champ } from '../components/Champ'
import { Cadenas, Oeil } from '../components/Icones'
import PanneauMarque from '../components/PanneauMarque'
import PiedAcces from '../components/PiedAcces'

/** Page ouverte depuis le lien reçu par e-mail : choix du nouveau mot de passe. */
export default function Reinitialiser() {
  const { reinitialiser } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const jetonLien = params.get('jeton') ?? ''
  const [mdp, setMdp] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [voir, setVoir] = useState(false)
  const [erreur, setErreur] = useState('')
  const [envoi, setEnvoi] = useState(false)

  async function valider(e: FormEvent) {
    e.preventDefault()
    setErreur('')
    if (mdp !== confirmation) {
      setErreur('Les deux mots de passe ne sont pas identiques.')
      return
    }
    setEnvoi(true)
    try {
      await reinitialiser(jetonLien, mdp)
      navigate('/projets', { replace: true })
    } catch (err) {
      setErreur((err as Error).message)
    } finally {
      setEnvoi(false)
    }
  }

  const oeil = (
    <button type="button" className="champ-action" onClick={() => setVoir(!voir)}
      aria-label={voir ? 'Masquer le mot de passe' : 'Afficher le mot de passe'} title={voir ? 'Masquer' : 'Afficher'}>
      <Oeil barre={voir} />
    </button>
  )

  return (
    <div className="page-accueil">
      <PanneauMarque />
      <main className="volet-acces">
        {jetonLien ? (
          <form className="formulaire-acces" onSubmit={valider}>
            <header>
              <h2>Nouveau mot de passe</h2>
              <p>Choisissez le mot de passe de votre compte MÉTRIXIA.</p>
            </header>
            <Champ libelle="Nouveau mot de passe" icone={<Cadenas />} required minLength={8} type={voir ? 'text' : 'password'}
              value={mdp} onChange={(e) => setMdp(e.target.value)} autoComplete="new-password"
              placeholder="8 caractères minimum" action={oeil} />
            <Champ libelle="Confirmez le mot de passe" icone={<Cadenas />} required minLength={8} type={voir ? 'text' : 'password'}
              value={confirmation} onChange={(e) => setConfirmation(e.target.value)} autoComplete="new-password" />
            {erreur && <div className="alerte alerte-erreur" role="alert">{erreur}</div>}
            <button className="bouton-acces bouton-nuit" disabled={envoi}>
              {envoi ? 'Veuillez patienter…' : 'Enregistrer et me connecter'}
            </button>
            <Link to="/?mode=oubli" className="lien lien-centre">Demander un nouveau lien</Link>
          </form>
        ) : (
          <div className="formulaire-acces">
            <header>
              <h2>Lien incomplet</h2>
              <p>Ouvrez le lien complet reçu par e-mail, ou demandez-en un nouveau.</p>
            </header>
            <Link to="/?mode=oubli" className="bouton-acces bouton-nuit">Demander un nouveau lien</Link>
            <Link to="/" className="lien lien-centre">Retour à la connexion</Link>
          </div>
        )}
        <PiedAcces />
      </main>
    </div>
  )
}
