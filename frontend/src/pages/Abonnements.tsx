import { Link } from 'react-router-dom'
import PanneauMarque from '../components/PanneauMarque'
import PiedAcces from '../components/PiedAcces'

const PUBLICS = [
  { titre: 'Entreprises BTP', texte: 'Métrés et DQE pour répondre aux appels d\'offres et suivre vos chantiers.' },
  { titre: 'Bureaux d\'études', texte: 'Contrôle des quantités et des pièces manquantes avant diffusion des plans.' },
  { titre: 'Métreurs', texte: 'Lecture des plans BET et métré assisté, poste par poste, avec ses formules.' },
]

/** Page publique : les offres d'abonnement ne sont pas encore publiées. */
export default function Abonnements() {
  return (
    <div className="page-accueil">
      <PanneauMarque />
      <main className="volet-acces">
        <div className="formulaire-acces">
          <header>
            <span className="pastille">Bientôt disponible</span>
            <h2>Les abonnements <span className="nom-marque">MÉTRIXIA</span></h2>
            <p>Nos offres sont en préparation, pour trois types d'utilisateurs :</p>
          </header>
          <ul className="publics-cibles">
            {PUBLICS.map((p) => <li key={p.titre}><strong>{p.titre}</strong><span>{p.texte}</span></li>)}
          </ul>
          <p className="muted">
            En attendant, la création d'un compte entreprise est ouverte : vous pouvez dès maintenant analyser vos plans,
            préparer vos métrés et vos DQE.
          </p>
          <Link to="/?mode=inscription" className="bouton-acces bouton-orange">Créer mon compte entreprise</Link>
          <Link to="/" className="lien lien-centre">Retour à la connexion</Link>
        </div>
        <PiedAcces />
      </main>
    </div>
  )
}
