import type { ReactNode } from 'react'

/** Indicateur de chargement : anneau orange et libellé. */
export function Chargement({ texte = 'Chargement…' }: { texte?: string }) {
  return (
    <div className="chargement" role="status">
      <span className="anneau" aria-hidden />
      {texte}
    </div>
  )
}

/** Titre de section : pastille d'icône, titre et sous-titre, actions à droite. */
export function EnTeteSection({ icone, titre, sousTitre, children }: {
  icone?: ReactNode; titre: ReactNode; sousTitre?: ReactNode; children?: ReactNode
}) {
  return (
    <div className="entete-section">
      {icone && <span className="pastille-icone">{icone}</span>}
      <div className="entete-section-texte">
        <h3>{titre}</h3>
        {sousTitre && <p>{sousTitre}</p>}
      </div>
      {children && <div className="entete-section-actions">{children}</div>}
    </div>
  )
}

/** État vide : grande icône, titre, texte et action facultative. */
export function EtatVide({ icone, titre, children }: { icone: ReactNode; titre: string; children?: ReactNode }) {
  return (
    <div className="etat-vide">
      <span className="etat-vide-icone">{icone}</span>
      <h3>{titre}</h3>
      {children}
    </div>
  )
}

/** En-tête de page de l'administration : surtitre, titre souligné d'orange, texte et actions. */
export function EnTetePage({ surtitre, titre, children, actions }: {
  surtitre: string; titre: ReactNode; children?: ReactNode; actions?: ReactNode
}) {
  return (
    <header className="entete-page">
      <div>
        <span className="surtitre">{surtitre}</span>
        <h1>{titre}</h1>
        {children && <p>{children}</p>}
      </div>
      {actions && <div className="entete-page-actions">{actions}</div>}
    </header>
  )
}
