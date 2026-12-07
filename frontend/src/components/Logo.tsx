import logo from '../assets/logo-metrixia.webp'
import logoBlanc from '../assets/logo-metrixia-blanc.webp'

/** Logo MÉTRIXIA (image fournie, détourée). `sombre` : variante à lettres blanches pour fond bleu nuit. `taille` : hauteur en px. */
export default function Logo({ sombre = false, taille = 40 }: { sombre?: boolean; taille?: number }) {
  return <img className="logo-metrixia" src={sombre ? logoBlanc : logo} alt="MÉTRIXIA" height={taille} style={{ height: taille }} />
}
