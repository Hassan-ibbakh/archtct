import { useState, type FormEvent, type InputHTMLAttributes, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAuth } from '../auth'
import { Batiment, Cadenas, Enveloppe, Oeil, Personnes } from '../components/Icones'
import PanneauMarque from '../components/PanneauMarque'

type Mode = 'connexion' | 'inscription'

/** Champ de saisie avec icône à gauche (et action facultative à droite). */
function Champ({ libelle, icone, action, ...input }: {
  libelle: string; icone: ReactNode; action?: ReactNode
} & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="champ">
      {libelle}
      <span className="champ-boite">
        <span className="champ-icone">{icone}</span>
        <input {...input} placeholder={input.placeholder ?? libelle} />
        {action}
      </span>
    </label>
  )
}

export default function Connexion() {
  const { connexion, inscription } = useAuth()
  const [params] = useSearchParams()
  const [mode, setMode] = useState<Mode>(params.get('mode') === 'inscription' ? 'inscription' : 'connexion')
  const [champs, setChamps] = useState({ email: '', mot_de_passe: '', nom: '', entreprise: '' })
  const [voirMdp, setVoirMdp] = useState(false)
  const [oubli, setOubli] = useState(false)
  const [erreur, setErreur] = useState('')
  const [envoi, setEnvoi] = useState(false)
  const maj = (k: keyof typeof champs) => (e: { target: { value: string } }) => setChamps({ ...champs, [k]: e.target.value })
  const changerMode = (m: Mode) => { setMode(m); setErreur(''); setOubli(false) }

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

  const inscrire = mode === 'inscription'
  return (
    <div className="page-accueil">
      <PanneauMarque />
      <main className="volet-acces">
        <form className="formulaire-acces" onSubmit={valider}>
          <header>
            <h2>{inscrire ? 'Créer votre compte entreprise' : <>Bienvenue sur <span className="nom-marque">MÉTRIXIA</span></>}</h2>
            <p>{inscrire ? 'Un compte par entreprise : vos projets et vos prix restent privés.' : 'Connectez-vous à votre espace professionnel.'}</p>
          </header>

          {inscrire && (
            <>
              <Champ libelle="Entreprise" icone={<Batiment />} required value={champs.entreprise}
                onChange={maj('entreprise')} autoComplete="organization" />
              <Champ libelle="Votre nom" icone={<Personnes />} required value={champs.nom}
                onChange={maj('nom')} autoComplete="name" />
            </>
          )}
          <Champ libelle="Adresse e-mail" icone={<Enveloppe />} required type="email" value={champs.email}
            onChange={maj('email')} autoComplete="email" />
          <Champ libelle="Mot de passe" icone={<Cadenas />} required type={voirMdp ? 'text' : 'password'}
            minLength={inscrire ? 8 : undefined} value={champs.mot_de_passe} onChange={maj('mot_de_passe')}
            autoComplete={inscrire ? 'new-password' : 'current-password'}
            placeholder={inscrire ? '8 caractères minimum' : 'Mot de passe'}
            action={
              <button type="button" className="champ-action" onClick={() => setVoirMdp(!voirMdp)}
                aria-label={voirMdp ? 'Masquer le mot de passe' : 'Afficher le mot de passe'} title={voirMdp ? 'Masquer' : 'Afficher'}>
                <Oeil barre={voirMdp} />
              </button>
            } />

          {!inscrire && (
            <div className="ligne-oubli">
              <button type="button" className="lien" onClick={() => setOubli(!oubli)} aria-expanded={oubli}>Mot de passe oublié ?</button>
            </div>
          )}
          {oubli && !inscrire && (
            <div className="alerte" role="status">
              Contactez l'administrateur de votre compte entreprise pour réinitialiser votre mot de passe.
              La réinitialisation par e-mail sera bientôt disponible.
            </div>
          )}
          {erreur && <div className="alerte alerte-erreur" role="alert">{erreur}</div>}

          <button className="bouton-acces bouton-nuit" disabled={envoi}>
            {envoi ? 'Veuillez patienter…' : inscrire ? 'Créer mon compte entreprise' : 'Se connecter'}
          </button>

          <div className="separateur"><span>{inscrire ? 'Déjà inscrit sur MÉTRIXIA ?' : 'Nouveau sur MÉTRIXIA ?'}</span></div>
          {inscrire ? (
            <button type="button" className="bouton-acces bouton-contour" onClick={() => changerMode('connexion')}>Se connecter</button>
          ) : (
            <button type="button" className="bouton-acces bouton-orange" onClick={() => changerMode('inscription')}>
              Créer mon compte entreprise
            </button>
          )}
          <Link to="/abonnements" className="lien lien-centre">Découvrir les abonnements</Link>
        </form>

        <footer className="pied-acces">
          <strong>M2N Link Solutions</strong>
          <span>Outil d'aide à la décision <i>•</i> Validation métier requise</span>
        </footer>
      </main>
    </div>
  )
}
