import { useState, type FormEvent } from 'react'
import { useAuth } from '../auth'
import { initiales } from '../format'
import { Champ } from '../components/Champ'
import { Batiment, Bouclier, Cadenas, Coche, Enveloppe, Oeil } from '../components/Icones'
import { EnTeteSection, EnTetePage } from '../components/Ui'

/** Page « Mon compte » : informations du compte et changement du mot de passe (espace client et administration). */
export default function MonCompte() {
  const { utilisateur } = useAuth()
  if (!utilisateur) return null
  return (
    <div className="pile">
      <EnTetePage surtitre="Mon compte" titre="Mon compte">
        Vos informations de connexion et votre mot de passe.
      </EnTetePage>
      <div className="grille-compte">
        <section className="carte">
          <div className="identite">
            <span className="avatar avatar-grand" aria-hidden>{initiales(utilisateur.nom)}</span>
            <div>
              <strong>{utilisateur.nom}</strong>
              {utilisateur.admin && <span className="badge badge-admin"><Bouclier taille={14} />Administrateur</span>}
            </div>
          </div>
          <dl className="infos-compte">
            <dt><Enveloppe taille={18} />Adresse e-mail</dt>
            <dd>{utilisateur.email}</dd>
            <dt><Batiment taille={18} />Entreprise</dt>
            <dd>{utilisateur.entreprise}</dd>
          </dl>
          <p className="muted petit">Pour changer d'adresse e-mail ou de nom d'entreprise, contactez M2N Link Solutions.</p>
        </section>
        <ChangerMotDePasse />
      </div>
    </div>
  )
}

function ChangerMotDePasse() {
  const { changerMotDePasse } = useAuth()
  const [actuel, setActuel] = useState('')
  const [nouveau, setNouveau] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [voir, setVoir] = useState(false)
  const [erreur, setErreur] = useState('')
  const [reussi, setReussi] = useState(false)
  const [envoi, setEnvoi] = useState(false)

  async function valider(e: FormEvent) {
    e.preventDefault()
    setErreur('')
    setReussi(false)
    if (nouveau !== confirmation) {
      setErreur('Les deux nouveaux mots de passe ne sont pas identiques.')
      return
    }
    if (nouveau === actuel) {
      setErreur("Le nouveau mot de passe doit être différent de l'actuel.")
      return
    }
    setEnvoi(true)
    try {
      await changerMotDePasse(actuel, nouveau)
      setActuel('')
      setNouveau('')
      setConfirmation('')
      setVoir(false)
      setReussi(true)
    } catch (err) {
      setErreur((err as Error).message)
    } finally {
      setEnvoi(false)
    }
  }

  const type = voir ? 'text' : 'password'
  const oeil = (
    <button type="button" className="champ-action" onClick={() => setVoir(!voir)}
      aria-label={voir ? 'Masquer les mots de passe' : 'Afficher les mots de passe'} title={voir ? 'Masquer' : 'Afficher'}>
      <Oeil barre={voir} />
    </button>
  )

  return (
    <section className="carte">
      <EnTeteSection icone={<Cadenas />} titre="Changer mon mot de passe"
        sousTitre="Vos autres sessions ouvertes (autre navigateur, autre appareil) seront fermées." />
      <form className="formulaire-compte" onSubmit={valider}>
        <Champ libelle="Mot de passe actuel" icone={<Cadenas />} required type={type} value={actuel}
          onChange={(e) => setActuel(e.target.value)} autoComplete="current-password" action={oeil} />
        <Champ libelle="Nouveau mot de passe" icone={<Cadenas />} required minLength={8} type={type} value={nouveau}
          onChange={(e) => setNouveau(e.target.value)} autoComplete="new-password" placeholder="8 caractères minimum" />
        <Champ libelle="Confirmez le nouveau mot de passe" icone={<Cadenas />} required minLength={8} type={type}
          value={confirmation} onChange={(e) => setConfirmation(e.target.value)} autoComplete="new-password" />
        {erreur && <div className="alerte alerte-erreur" role="alert">{erreur}</div>}
        {reussi && (
          <div className="alerte alerte-ok" role="status">
            <Coche taille={18} /> Mot de passe modifié. Utilisez-le à votre prochaine connexion.
          </div>
        )}
        <div>
          <button className="btn btn-primaire" disabled={envoi}>
            {envoi ? 'Enregistrement…' : 'Enregistrer le nouveau mot de passe'}
          </button>
        </div>
      </form>
    </section>
  )
}
