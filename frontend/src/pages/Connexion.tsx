import { useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { envoyer, get } from '../api'
import { useAuth } from '../auth'
import { Champ } from '../components/Champ'
import { Batiment, Cadenas, Enveloppe, Oeil, Personnes } from '../components/Icones'
import PanneauMarque from '../components/PanneauMarque'
import PiedAcces from '../components/PiedAcces'
import type { Sante } from '../types'

type Mode = 'connexion' | 'inscription' | 'oubli'
const MODES: Mode[] = ['connexion', 'inscription', 'oubli']

export default function Connexion() {
  const { connexion, inscription } = useAuth()
  const [params] = useSearchParams()
  const demande = params.get('mode') as Mode
  const [mode, setMode] = useState<Mode>(MODES.includes(demande) ? demande : 'connexion')
  const [champs, setChamps] = useState({ email: '', mot_de_passe: '', nom: '', entreprise: '' })
  const [voirMdp, setVoirMdp] = useState(false)
  const [erreur, setErreur] = useState('')
  const [info, setInfo] = useState('')
  const [envoi, setEnvoi] = useState(false)
  // L'envoi d'e-mails n'est disponible que s'il est configuré sur le serveur.
  const sante = useQuery({ queryKey: ['sante'], queryFn: () => get<Sante>('/sante'), staleTime: Infinity })
  const emailDisponible = !!sante.data?.email_disponible
  const maj = (k: keyof typeof champs) => (e: { target: { value: string } }) => setChamps({ ...champs, [k]: e.target.value })
  const changerMode = (m: Mode) => { setMode(m); setErreur(''); setInfo('') }

  async function valider(e: FormEvent) {
    e.preventDefault()
    setErreur('')
    setInfo('')
    setEnvoi(true)
    try {
      if (mode === 'connexion') await connexion(champs.email, champs.mot_de_passe)
      else if (mode === 'inscription') await inscription(champs)
      else setInfo((await envoyer<{ message: string }>('POST', '/auth/mot-de-passe-oublie', { email: champs.email })).message)
    } catch (err) {
      setErreur((err as Error).message)
    } finally {
      setEnvoi(false)
    }
  }

  const oeil = (
    <button type="button" className="champ-action" onClick={() => setVoirMdp(!voirMdp)}
      aria-label={voirMdp ? 'Masquer le mot de passe' : 'Afficher le mot de passe'} title={voirMdp ? 'Masquer' : 'Afficher'}>
      <Oeil barre={voirMdp} />
    </button>
  )
  const champEmail = (
    <Champ libelle="Adresse e-mail" icone={<Enveloppe />} required type="email" value={champs.email}
      onChange={maj('email')} autoComplete="email" />
  )

  return (
    <div className="page-accueil">
      <PanneauMarque />
      <main className="volet-acces">
        {mode === 'oubli' ? (
          <form className="formulaire-acces" onSubmit={valider}>
            <header>
              <h2>Mot de passe oublié</h2>
              <p>{emailDisponible
                ? 'Indiquez votre adresse e-mail : vous recevrez un lien pour choisir un nouveau mot de passe.'
                : 'La réinitialisation par e-mail n\'est pas encore disponible.'}</p>
            </header>
            {emailDisponible ? (
              <>
                {champEmail}
                {info && <div className="alerte alerte-ok" role="status">{info}</div>}
                {erreur && <div className="alerte alerte-erreur" role="alert">{erreur}</div>}
                <button className="bouton-acces bouton-nuit" disabled={envoi}>
                  {envoi ? 'Envoi en cours…' : info ? 'Renvoyer le lien' : 'Recevoir le lien'}
                </button>
              </>
            ) : (
              <div className="alerte" role="status">
                Contactez l'administrateur de votre compte entreprise pour réinitialiser votre mot de passe.
              </div>
            )}
            <button type="button" className="lien lien-centre" onClick={() => changerMode('connexion')}>Retour à la connexion</button>
          </form>
        ) : (
          <form className="formulaire-acces" onSubmit={valider}>
            <header>
              <h2>{mode === 'inscription' ? 'Créer votre compte entreprise' : <>Bienvenue sur <span className="nom-marque">MÉTRIXIA</span></>}</h2>
              <p>{mode === 'inscription' ? 'Un compte par entreprise : vos projets et vos prix restent privés.' : 'Connectez-vous à votre espace professionnel.'}</p>
            </header>

            {mode === 'inscription' && (
              <>
                <Champ libelle="Entreprise" icone={<Batiment />} required value={champs.entreprise}
                  onChange={maj('entreprise')} autoComplete="organization" />
                <Champ libelle="Votre nom" icone={<Personnes />} required value={champs.nom}
                  onChange={maj('nom')} autoComplete="name" />
              </>
            )}
            {champEmail}
            <Champ libelle="Mot de passe" icone={<Cadenas />} required type={voirMdp ? 'text' : 'password'}
              minLength={mode === 'inscription' ? 8 : undefined} value={champs.mot_de_passe} onChange={maj('mot_de_passe')}
              autoComplete={mode === 'inscription' ? 'new-password' : 'current-password'}
              placeholder={mode === 'inscription' ? '8 caractères minimum' : 'Mot de passe'} action={oeil} />

            {mode === 'connexion' && (
              <div className="ligne-oubli">
                <button type="button" className="lien" onClick={() => changerMode('oubli')}>Mot de passe oublié ?</button>
              </div>
            )}
            {erreur && <div className="alerte alerte-erreur" role="alert">{erreur}</div>}

            <button className="bouton-acces bouton-nuit" disabled={envoi}>
              {envoi ? 'Veuillez patienter…' : mode === 'inscription' ? 'Créer mon compte entreprise' : 'Se connecter'}
            </button>

            <div className="separateur"><span>{mode === 'inscription' ? 'Déjà inscrit sur MÉTRIXIA ?' : 'Nouveau sur MÉTRIXIA ?'}</span></div>
            {mode === 'inscription' ? (
              <button type="button" className="bouton-acces bouton-contour" onClick={() => changerMode('connexion')}>Se connecter</button>
            ) : (
              <button type="button" className="bouton-acces bouton-orange" onClick={() => changerMode('inscription')}>
                Créer mon compte entreprise
              </button>
            )}
            <Link to="/abonnements" className="lien lien-centre">Découvrir les abonnements</Link>
          </form>
        )}
        <PiedAcces />
      </main>
    </div>
  )
}
