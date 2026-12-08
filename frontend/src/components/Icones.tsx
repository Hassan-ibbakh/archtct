import type { ReactNode } from 'react'

/** Icônes au trait (24 × 24), couleur héritée du texte (currentColor). */
type P = { taille?: number }
function Icone({ children, taille = 22 }: { children: ReactNode; taille?: number }) {
  return (
    <svg width={taille} height={taille} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden focusable="false">
      {children}
    </svg>
  )
}

/* ---------- page d'accueil ---------- */

export const Chrono = ({ taille = 30 }: P) => (
  <Icone taille={taille}><circle cx="12" cy="13.5" r="7.5" /><path d="M12 9.5v4l2.5 2M10 3h4M12 3v3M18.5 6.5l1.2-1.2" /></Icone>
)

export const DocumentLoupe = ({ taille = 30 }: P) => (
  <Icone taille={taille}>
    <path d="M13 21H6a1.5 1.5 0 0 1-1.5-1.5v-15A1.5 1.5 0 0 1 6 3h7.5L18 7.5V10" /><path d="M13.5 3v4.5H18" />
    <path d="M7.5 11h5M7.5 14h3M7.5 8h3" /><circle cx="16.5" cy="16.5" r="3" /><path d="m18.7 18.7 2.3 2.3" />
  </Icone>
)

export const FichierExcel = ({ taille = 30 }: P) => (
  <Icone taille={taille}>
    <path d="M14 3H7a1.5 1.5 0 0 0-1.5 1.5v15A1.5 1.5 0 0 0 7 21h10a1.5 1.5 0 0 0 1.5-1.5V7.5L14 3Z" />
    <path d="M14 3v4.5h4.5M9.5 11.5l5 6M14.5 11.5l-5 6" />
  </Icone>
)

export const Personnes = ({ taille = 26 }: P) => (
  <Icone taille={taille}>
    <circle cx="12" cy="8" r="3" /><path d="M6.5 19a5.5 5.5 0 0 1 11 0" />
    <circle cx="5" cy="10" r="2.2" /><path d="M1.5 18a3.6 3.6 0 0 1 4.5-3.4" />
    <circle cx="19" cy="10" r="2.2" /><path d="M22.5 18a3.6 3.6 0 0 0-4.5-3.4" />
  </Icone>
)

export const Enveloppe = ({ taille }: P) => (
  <Icone taille={taille}><rect x="3" y="5.5" width="18" height="13" rx="1.5" /><path d="m3.5 6.5 8.5 6.5 8.5-6.5" /></Icone>
)

export const Cadenas = ({ taille }: P) => (
  <Icone taille={taille}><rect x="5" y="10.5" width="14" height="10" rx="1.5" /><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3M12 14.5v2.5" /></Icone>
)

export const Oeil = ({ barre = false, taille }: P & { barre?: boolean }) => (
  <Icone taille={taille}>
    <path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12Z" /><circle cx="12" cy="12" r="3" />
    {barre && <path d="M4 20 20 4" />}
  </Icone>
)

export const Batiment = ({ taille }: P) => (
  <Icone taille={taille}><path d="M4 21V9l6-4v16M10 21V3l10 5v13M2 21h20M13.5 10h3M13.5 14h3M6.5 12h1M6.5 16h1" /></Icone>
)

/* ---------- application ---------- */

/** Plan BET : feuille quadrillée avec cotation. */
export const Plan = ({ taille }: P) => (
  <Icone taille={taille}>
    <rect x="3.5" y="3.5" width="17" height="17" rx="1.5" /><path d="M3.5 9h7v11.5M10.5 14h10M14.5 3.5V9h6" />
    <path d="M6 6.2h2.5" strokeWidth="1.2" />
  </Icone>
)

/** Métré : règle graduée. */
export const Regle = ({ taille }: P) => (
  <Icone taille={taille}>
    <path d="m3.5 15.5 12-12 5 5-12 12-5-5Z" /><path d="m7.5 11.5 2 2M10 9l1.5 1.5M12.5 6.5l2 2M5 14l1.5 1.5" />
  </Icone>
)

/** Prix unitaires : étiquette. */
export const Etiquette = ({ taille }: P) => (
  <Icone taille={taille}>
    <path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.5 1.5 0 0 1 0 2.1l-6.4 6.4a1.5 1.5 0 0 1-2.1 0L3.5 12.2Z" />
    <circle cx="8" cy="8" r="1.6" />
  </Icone>
)

/** DQE : tableau chiffré. */
export const Tableau = ({ taille }: P) => (
  <Icone taille={taille}>
    <rect x="3.5" y="4" width="17" height="16" rx="1.5" /><path d="M3.5 9h17M3.5 14.5h17M9.5 9v11" />
  </Icone>
)

/** Audit : document validé. */
export const Profil = ({ taille }: P) => (
  <Icone taille={taille}><circle cx="12" cy="8" r="3.6" /><path d="M5 20a7 7 0 0 1 14 0" /></Icone>
)

export const Repere = ({ taille }: P) => (
  <Icone taille={taille}><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11Z" /><circle cx="12" cy="10" r="2.3" /></Icone>
)

export const Telephone = ({ taille }: P) => (
  <Icone taille={taille}>
    <path d="M5 4h3.2l1.6 4-2 1.3a11 11 0 0 0 4.9 4.9l1.3-2 4 1.6V17a2 2 0 0 1-2 2A15 15 0 0 1 3 6a2 2 0 0 1 2-2Z" />
  </Icone>
)

export const Bouclier = ({ taille }: P) => (
  <Icone taille={taille}>
    <path d="M12 3 4.5 6v5.5c0 4.6 3.2 8.2 7.5 9.5 4.3-1.3 7.5-4.9 7.5-9.5V6L12 3Z" /><path d="m8.8 12.2 2.3 2.3 4.3-4.6" />
  </Icone>
)

export const Dossier = ({ taille }: P) => (
  <Icone taille={taille}>
    <path d="M3.5 7V5.5a1 1 0 0 1 1-1h5l2 2.5h8a1 1 0 0 1 1 1V18.5a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1V7Z" /><path d="M3.5 10h17" />
  </Icone>
)

export const Plus = ({ taille }: P) => <Icone taille={taille}><path d="M12 5v14M5 12h14" /></Icone>

export const Sortie = ({ taille }: P) => (
  <Icone taille={taille}><path d="M14 4.5h4a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5h-4M10 16.5 5.5 12 10 7.5M5.5 12H15" /></Icone>
)

export const Corbeille = ({ taille }: P) => (
  <Icone taille={taille}><path d="M4.5 6.5h15M9.5 6.5V4.5h5v2M6.5 6.5l.8 13a1 1 0 0 0 1 1h7.4a1 1 0 0 0 1-1l.8-13M10 10.5v6M14 10.5v6" /></Icone>
)

export const Televerser = ({ taille }: P) => (
  <Icone taille={taille}>
    <path d="M7 18.5H6a4 4 0 0 1-.6-8 6 6 0 0 1 11.7-1.4A4.5 4.5 0 0 1 17.5 18.5H17" /><path d="M12 20v-8.5M8.8 14.5 12 11.3l3.2 3.2" />
  </Icone>
)

export const Telecharger = ({ taille }: P) => (
  <Icone taille={taille}><path d="M12 4v11M7.5 10.5 12 15l4.5-4.5M4.5 19.5h15" /></Icone>
)

export const Crayon = ({ taille }: P) => (
  <Icone taille={taille}><path d="M4.5 19.5 5.3 15.6 15.6 5.3a1.8 1.8 0 0 1 2.6 0l.5.5a1.8 1.8 0 0 1 0 2.6L8.4 18.7l-3.9.8ZM13.8 7.1l3.1 3.1" /></Icone>
)

export const Chevron = ({ taille, sens = 'droite' }: P & { sens?: 'droite' | 'gauche' }) => (
  <Icone taille={taille}><path d={sens === 'droite' ? 'm9.5 6 6 6-6 6' : 'm14.5 6-6 6 6 6'} /></Icone>
)

export const Fleche = ({ taille }: P) => <Icone taille={taille}><path d="M5 12h14M13.5 6.5 19 12l-5.5 5.5" /></Icone>

/** Analyse automatique : éclair. */
export const Eclair = ({ taille }: P) => <Icone taille={taille}><path d="M13 3 5.5 13.5H12L11 21l7.5-10.5H12L13 3Z" /></Icone>

export const Calendrier = ({ taille }: P) => (
  <Icone taille={taille}><rect x="4" y="5.5" width="16" height="15" rx="1.5" /><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4" /></Icone>
)

export const Loupe = ({ taille }: P) => (
  <Icone taille={taille}><circle cx="10.5" cy="10.5" r="6" /><path d="m15 15 5 5" /></Icone>
)

export const Copier = ({ taille }: P) => (
  <Icone taille={taille}><rect x="8.5" y="8.5" width="11" height="11" rx="1.5" /><path d="M15.5 8.5v-3a1 1 0 0 0-1-1h-9a1 1 0 0 0-1 1v9a1 1 0 0 0 1 1h3" /></Icone>
)

export const Coche = ({ taille }: P) => <Icone taille={taille}><path d="m5 12.5 4.5 4.5L19 7.5" /></Icone>

export const Croix = ({ taille }: P) => <Icone taille={taille}><path d="M6.5 6.5l11 11M17.5 6.5l-11 11" /></Icone>

export const Attention = ({ taille }: P) => (
  <Icone taille={taille}><path d="M12 4 2.8 19.5h18.4L12 4Z" /><path d="M12 10v4.5M12 17.2v.1" /></Icone>
)

export const Info = ({ taille }: P) => (
  <Icone taille={taille}><circle cx="12" cy="12" r="8.5" /><path d="M12 11v5.5M12 7.8v.1" /></Icone>
)

export const Zoom = ({ taille }: P) => (
  <Icone taille={taille}><circle cx="10.5" cy="10.5" r="6" /><path d="m15 15 5 5M10.5 8v5M8 10.5h5" /></Icone>
)

/** Tableau de bord : quatre tuiles. */
export const Tuiles = ({ taille }: P) => (
  <Icone taille={taille}>
    <rect x="4" y="4" width="7" height="8" rx="1.2" /><rect x="13" y="4" width="7" height="5" rx="1.2" />
    <rect x="4" y="14" width="7" height="6" rx="1.2" /><rect x="13" y="11" width="7" height="9" rx="1.2" />
  </Icone>
)

/** Basculer d'un espace à l'autre. */
export const Bascule = ({ taille }: P) => (
  <Icone taille={taille}><path d="M4 8h14M14.5 4.5 18 8l-3.5 3.5M20 16H6M9.5 12.5 6 16l3.5 3.5" /></Icone>
)

/** Revenus : courbe montante. */
export const Courbe = ({ taille }: P) => (
  <Icone taille={taille}><path d="M4 19.5h16" /><path d="m5 15 4.5-4.5 3.5 3 6-6.5" /><path d="M15 7h4v4" /></Icone>
)
