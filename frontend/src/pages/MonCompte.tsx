import { useState, type FormEvent, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { envoyer, get } from '../api'
import { useAuth } from '../auth'
import { initiales } from '../format'
import { Champ } from '../components/Champ'
import { Batiment, Bouclier, Cadenas, Coche, Enveloppe, Etiquette, Oeil, Profil, Repere, Telephone } from '../components/Icones'
import { Chargement, EnTeteSection, EnTetePage } from '../components/Ui'
import type { Compte, Coordonnees } from '../types'

/**
 * Page « Mon compte » (espace client et administration) : informations personnelles, coordonnées de
 * l'entreprise et mot de passe.
 */
export default function MonCompte() {
  const compte = useQuery({ queryKey: ['compte'], queryFn: () => get<Compte>('/compte') })
  if (compte.isLoading) return <Chargement texte="Chargement de votre compte…" />
  if (compte.error || !compte.data) return <div className="alerte alerte-erreur">{(compte.error as Error)?.message}</div>
  return (
    <div className="pile">
      <EnTetePage surtitre="Mon compte" titre="Mon compte">
        Vos informations personnelles, les coordonnées de votre entreprise et votre mot de passe.
      </EnTetePage>
      <div className="grille-compte">
        <MesInformations />
        <ChangerMotDePasse />
        <MonEntreprise depart={compte.data.entreprise} />
      </div>
    </div>
  )
}

/** Message de réussite ou d'erreur sous un formulaire. */
function Retour({ erreur, reussite }: { erreur: string; reussite: string }) {
  if (erreur) return <div className="alerte alerte-erreur" role="alert">{erreur}</div>
  if (reussite) return <div className="alerte alerte-ok" role="status"><Coche taille={18} /> {reussite}</div>
  return null
}

function BoutonEnregistrer({ envoi, children }: { envoi: boolean; children: ReactNode }) {
  return (
    <div>
      <button className="btn btn-primaire" disabled={envoi}>{envoi ? 'Enregistrement…' : children}</button>
    </div>
  )
}

function MesInformations() {
  const { utilisateur, actualiser } = useAuth()
  const qc = useQueryClient()
  const [nom, setNom] = useState(utilisateur?.nom ?? '')
  const [email, setEmail] = useState(utilisateur?.email ?? '')
  const [mdp, setMdp] = useState('')
  const [reussite, setReussite] = useState('')
  const maj = useMutation({
    mutationFn: () => envoyer('PUT', '/compte/profil', { nom, email, mot_de_passe: mdp }),
    onSuccess: async () => {
      setMdp('')
      setReussite('Informations enregistrées.')
      await actualiser()
      qc.invalidateQueries({ queryKey: ['compte'] })
    },
    onError: () => setReussite(''),
  })
  if (!utilisateur) return null
  const adresseChangee = email.trim().toLowerCase() !== utilisateur.email

  function valider(e: FormEvent) {
    e.preventDefault()
    setReussite('')
    maj.mutate()
  }

  return (
    <section className="carte">
      <div className="identite">
        <span className="avatar avatar-grand" aria-hidden>{initiales(utilisateur.nom)}</span>
        <div>
          <h3>Mes informations</h3>
          {utilisateur.admin
            ? <span className="badge badge-admin"><Bouclier taille={14} />Administrateur</span>
            : <span className="muted petit">Votre nom et votre adresse de connexion.</span>}
        </div>
      </div>
      <form className="formulaire-compte" onSubmit={valider}>
        <Champ libelle="Nom et prénom" icone={<Profil />} required maxLength={200} value={nom}
          onChange={(e) => setNom(e.target.value)} autoComplete="name" />
        <Champ libelle="Adresse e-mail" icone={<Enveloppe />} required type="email" maxLength={254} value={email}
          onChange={(e) => setEmail(e.target.value)} autoComplete="email" disabled={utilisateur.admin} />
        {utilisateur.admin && (
          <p className="muted petit">L'adresse d'un administrateur se change dans la configuration du serveur.</p>
        )}
        {adresseChangee && (
          <>
            <p className="muted petit">C'est avec cette nouvelle adresse que vous vous connecterez. Confirmez avec votre mot de passe.</p>
            <Champ libelle="Mot de passe actuel" icone={<Cadenas />} required type="password" value={mdp}
              onChange={(e) => setMdp(e.target.value)} autoComplete="current-password" />
          </>
        )}
        <Retour erreur={maj.error ? (maj.error as Error).message : ''} reussite={reussite} />
        <BoutonEnregistrer envoi={maj.isPending}>Enregistrer</BoutonEnregistrer>
      </form>
    </section>
  )
}

function MonEntreprise({ depart }: { depart: Coordonnees }) {
  const { actualiser } = useAuth()
  const qc = useQueryClient()
  const [c, setC] = useState<Coordonnees>(depart)
  const [reussite, setReussite] = useState('')
  const champ = (cle: keyof Coordonnees) => ({
    value: c[cle],
    onChange: (e: { target: { value: string } }) => setC({ ...c, [cle]: e.target.value }),
  })
  const maj = useMutation({
    mutationFn: () => envoyer<Coordonnees>('PUT', '/compte/entreprise', c),
    onSuccess: async (enregistrees) => {
      setC(enregistrees)
      setReussite('Coordonnées enregistrées.')
      await actualiser()
      qc.invalidateQueries({ queryKey: ['compte'] })
    },
    onError: () => setReussite(''),
  })

  function valider(e: FormEvent) {
    e.preventDefault()
    setReussite('')
    maj.mutate()
  }

  return (
    <section className="carte carte-large">
      <EnTeteSection icone={<Batiment />} titre="Mon entreprise"
        sousTitre="Ces coordonnées figurent sur vos factures d'abonnement." />
      <form className="formulaire-compte formulaire-large" onSubmit={valider}>
        <div className="grille-2">
          <Champ libelle="Raison sociale" icone={<Batiment />} required maxLength={200} {...champ('nom')}
            autoComplete="organization" />
          <Champ libelle="ICE" icone={<Etiquette />} inputMode="numeric" maxLength={20} {...champ('ice')}
            placeholder="15 chiffres" />
          <Champ libelle="Adresse" icone={<Repere />} maxLength={300} {...champ('adresse')} autoComplete="street-address" />
          <Champ libelle="Ville" icone={<Repere />} maxLength={100} {...champ('ville')} autoComplete="address-level2" />
          <Champ libelle="Téléphone" icone={<Telephone />} type="tel" maxLength={30} {...champ('telephone')}
            autoComplete="tel" placeholder="+212 6 12 34 56 78" />
        </div>
        <Retour erreur={maj.error ? (maj.error as Error).message : ''} reussite={reussite} />
        <BoutonEnregistrer envoi={maj.isPending}>Enregistrer les coordonnées</BoutonEnregistrer>
      </form>
    </section>
  )
}

function ChangerMotDePasse() {
  const { changerMotDePasse } = useAuth()
  const [actuel, setActuel] = useState('')
  const [nouveau, setNouveau] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [voir, setVoir] = useState(false)
  const [erreur, setErreur] = useState('')
  const [reussite, setReussite] = useState('')
  const [envoi, setEnvoi] = useState(false)

  async function valider(e: FormEvent) {
    e.preventDefault()
    setErreur('')
    setReussite('')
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
      setReussite('Mot de passe modifié. Utilisez-le à votre prochaine connexion.')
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
        <Retour erreur={erreur} reussite={reussite} />
        <BoutonEnregistrer envoi={envoi}>Enregistrer le nouveau mot de passe</BoutonEnregistrer>
      </form>
    </section>
  )
}
