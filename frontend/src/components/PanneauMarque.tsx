import batiment from '../assets/batiment.webp'
import { Chrono, DocumentLoupe, FichierExcel, Personnes } from './Icones'
import Logo from './Logo'

const ATOUTS = [
  { icone: <Chrono />, texte: 'Gagnez du temps sur vos métrés' },
  { icone: <DocumentLoupe />, texte: 'Identifiez les données manquantes' },
  { icone: <FichierExcel />, texte: 'Préparez vos DQE et exports Excel' },
]

/** Panneau de présentation (bleu nuit) des pages ouvertes sans connexion. */
export default function PanneauMarque() {
  return (
    <section className="panneau-marque">
      <img className="panneau-illustration" src={batiment} alt="" />
      <div className="panneau-texte">
        <Logo sombre taille={64} />
        <h1>Le métré intelligent,<br />du plan au chiffrage.</h1>
        <span className="soulignement" aria-hidden />
        <p className="accroche">Analysez vos plans BET, préparez vos métrés et estimez vos travaux en dirhams.</p>
        <ul className="atouts">
          {ATOUTS.map((a) => (
            <li key={a.texte}><span className="atout-icone">{a.icone}</span>{a.texte}</li>
          ))}
        </ul>
        <p className="publics"><Personnes /> Entreprises BTP <i>•</i> BET <i>•</i> Métreurs</p>
      </div>
    </section>
  )
}
