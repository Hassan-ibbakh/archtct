import type { InputHTMLAttributes, ReactNode } from 'react'

/** Champ de saisie des pages d'accès : icône à gauche, action facultative à droite (afficher le mot de passe). */
export function Champ({ libelle, icone, action, ...input }: {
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
