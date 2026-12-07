/** Pictogramme MÉTRIXIA : ossature de bâtiment posée sur deux règles graduées (trait orange). */
export function Pictogramme({ taille = 40 }: { taille?: number }) {
  const graduations = (n: number, f: (i: number) => string) => Array.from({ length: n }, (_, i) => f(i)).join(' ')
  return (
    <svg width={taille * 1.15} height={taille} viewBox="0 0 46 40" fill="none" stroke="var(--orange)" strokeWidth="1.6"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      {/* règles */}
      <path d="M3 3v34h40" />
      <path d={graduations(8, (i) => `M3 ${7 + i * 4}h${i % 2 ? 1.6 : 3}`)} strokeWidth="1" />
      <path d={graduations(10, (i) => `M${7 + i * 4} 37v-${i % 2 ? 1.6 : 3}`)} strokeWidth="1" />
      {/* bâtiment : corps bas, étage en retrait, toit à deux pans */}
      <path d="M9 33V17h12M21 33V11l8-6 8 6v22" />
      <path d="M9 33h30M41 33V19h-4" />
      <path d="M13 21v4M17 21v4M13 28v3M17 28v3M25 15v5M29 15v5M33 15v5M25 24v5M29 24v5M33 24v5" strokeWidth="1.3" />
    </svg>
  )
}

/** Logo complet. `sombre` : sur fond bleu (texte blanc) ; sinon sur fond clair (texte bleu nuit). */
export default function Logo({ sombre = false, taille = 40 }: { sombre?: boolean; taille?: number }) {
  return (
    <span className={`logo-metrixia${sombre ? ' sombre' : ''}`} style={{ fontSize: taille * 0.62 }}>
      <Pictogramme taille={taille} />
      <span className="logo-separateur" aria-hidden />
      <span className="logo-nom">MÉTRIX<span className="logo-ia">IA</span></span>
    </span>
  )
}
