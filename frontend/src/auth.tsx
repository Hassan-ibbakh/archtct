import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { envoyer, get, jeton, quandSessionExpiree } from './api'
import type { Utilisateur } from './types'

interface Contexte {
  utilisateur: Utilisateur | null
  chargement: boolean
  connexion: (email: string, motDePasse: string) => Promise<void>
  inscription: (donnees: { email: string; mot_de_passe: string; nom: string; entreprise: string }) => Promise<void>
  /** Nouveau mot de passe à partir du lien reçu par e-mail ; ouvre la session. */
  reinitialiser: (jetonLien: string, motDePasse: string) => Promise<void>
  /** Change le mot de passe ; la session continue avec le nouveau jeton, les autres sont fermées. */
  changerMotDePasse: (actuel: string, nouveau: string) => Promise<void>
  /** Relit l'utilisateur connecté (après modification du nom, de l'adresse ou de l'entreprise). */
  actualiser: () => Promise<void>
  deconnexion: () => void
}

const AuthContext = createContext<Contexte | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [utilisateur, setUtilisateur] = useState<Utilisateur | null>(null)
  const [chargement, setChargement] = useState(!!jeton.lire())
  const qc = useQueryClient()

  const deconnexion = useCallback(() => {
    jeton.effacer()
    setUtilisateur(null)
    qc.clear()
  }, [qc])

  useEffect(() => {
    quandSessionExpiree(deconnexion)
    if (!jeton.lire()) return
    get<Utilisateur>('/auth/moi')
      .then(setUtilisateur)
      .catch(() => jeton.effacer())
      .finally(() => setChargement(false))
  }, [deconnexion])

  const ouvrirSession = useCallback(async (j: string) => {
    jeton.ecrire(j)
    setUtilisateur(await get<Utilisateur>('/auth/moi'))
  }, [])

  const valeur = useMemo<Contexte>(
    () => ({
      utilisateur,
      chargement,
      deconnexion,
      connexion: async (email, mot_de_passe) => {
        const r = await envoyer<{ access_token: string }>('POST', '/auth/connexion', { email, mot_de_passe })
        await ouvrirSession(r.access_token)
      },
      inscription: async (donnees) => {
        const r = await envoyer<{ access_token: string }>('POST', '/auth/inscription', donnees)
        await ouvrirSession(r.access_token)
      },
      reinitialiser: async (jetonLien, mot_de_passe) => {
        const r = await envoyer<{ access_token: string }>('POST', '/auth/reinitialiser', { jeton: jetonLien, mot_de_passe })
        await ouvrirSession(r.access_token)
      },
      actualiser: async () => setUtilisateur(await get<Utilisateur>('/auth/moi')),
      changerMotDePasse: async (actuel, nouveau) => {
        const r = await envoyer<{ access_token: string }>('POST', '/auth/mot-de-passe', { actuel, nouveau })
        await ouvrirSession(r.access_token)
      },
    }),
    [utilisateur, chargement, deconnexion, ouvrirSession],
  )
  return <AuthContext.Provider value={valeur}>{children}</AuthContext.Provider>
}

export function useAuth(): Contexte {
  const c = useContext(AuthContext)
  if (!c) throw new Error('useAuth hors de AuthProvider')
  return c
}
