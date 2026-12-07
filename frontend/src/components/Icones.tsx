import type { ReactNode } from 'react'

/** Icônes au trait (24 × 24), couleur héritée du texte (currentColor). */
function Icone({ children, taille = 22 }: { children: ReactNode; taille?: number }) {
  return (
    <svg width={taille} height={taille} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      {children}
    </svg>
  )
}

export const Chrono = () => (
  <Icone taille={30}><circle cx="12" cy="13.5" r="7.5" /><path d="M12 9.5v4l2.5 2M10 3h4M12 3v3M18.5 6.5l1.2-1.2" /></Icone>
)

export const DocumentLoupe = () => (
  <Icone taille={30}>
    <path d="M13 21H6a1.5 1.5 0 0 1-1.5-1.5v-15A1.5 1.5 0 0 1 6 3h7.5L18 7.5V10" /><path d="M13.5 3v4.5H18" />
    <path d="M7.5 11h5M7.5 14h3M7.5 8h3" /><circle cx="16.5" cy="16.5" r="3" /><path d="m18.7 18.7 2.3 2.3" />
  </Icone>
)

export const FichierExcel = () => (
  <Icone taille={30}>
    <path d="M14 3H7a1.5 1.5 0 0 0-1.5 1.5v15A1.5 1.5 0 0 0 7 21h10a1.5 1.5 0 0 0 1.5-1.5V7.5L14 3Z" />
    <path d="M14 3v4.5h4.5M9.5 11.5l5 6M14.5 11.5l-5 6" />
  </Icone>
)

export const Personnes = () => (
  <Icone taille={26}>
    <circle cx="12" cy="8" r="3" /><path d="M6.5 19a5.5 5.5 0 0 1 11 0" />
    <circle cx="5" cy="10" r="2.2" /><path d="M1.5 18a3.6 3.6 0 0 1 4.5-3.4" />
    <circle cx="19" cy="10" r="2.2" /><path d="M22.5 18a3.6 3.6 0 0 0-4.5-3.4" />
  </Icone>
)

export const Enveloppe = () => (
  <Icone><rect x="3" y="5.5" width="18" height="13" rx="1.5" /><path d="m3.5 6.5 8.5 6.5 8.5-6.5" /></Icone>
)

export const Cadenas = () => (
  <Icone><rect x="5" y="10.5" width="14" height="10" rx="1.5" /><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3M12 14.5v2.5" /></Icone>
)

export const Oeil = ({ barre = false }: { barre?: boolean }) => (
  <Icone>
    <path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12Z" /><circle cx="12" cy="12" r="3" />
    {barre && <path d="M4 20 20 4" />}
  </Icone>
)

export const Batiment = () => (
  <Icone><path d="M4 21V9l6-4v16M10 21V3l10 5v13M2 21h20M13.5 10h3M13.5 14h3M6.5 12h1M6.5 16h1" /></Icone>
)
