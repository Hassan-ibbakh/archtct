import { Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { BandeauAbonnement } from './abonnement'
import { useAuth } from './auth'
import { Batiment, Bouclier, Dossier, Etiquette, Sortie } from './components/Icones'
import Logo from './components/Logo'
import { Chargement } from './components/Ui'
import AbonnementPage from './pages/Abonnement'
import Abonnements from './pages/Abonnements'
import Admin from './pages/Admin'
import Connexion from './pages/Connexion'
import Projets from './pages/Projets'
import Reinitialiser from './pages/Reinitialiser'
import ProjetPage from './pages/Projet'

const initiales = (nom: string) =>
  nom.trim().split(/\s+/).slice(0, 2).map((m) => m[0]?.toUpperCase() ?? '').join('') || '?'

export default function App() {
  const { utilisateur, chargement, deconnexion } = useAuth()
  const { pathname } = useLocation()
  if (chargement) return <div className="centre"><Chargement /></div>
  // Lien reçu par e-mail : s'ouvre aussi dans un navigateur où une session est déjà ouverte.
  if (pathname === '/reinitialiser') return <Reinitialiser />
  if (!utilisateur) {
    return (
      <Routes>
        <Route path="/abonnements" element={<Abonnements />} />
        <Route path="*" element={<Connexion />} />
      </Routes>
    )
  }
  return (
    <div className="app">
      <header className="barre">
        <div className="barre-interieur">
          <Link to="/projets" className="marque" aria-label="MÉTRIXIA — mes projets">
            <Logo sombre taille={34} />
          </Link>
          <span className="marque-entreprise" title="Votre entreprise"><Batiment taille={18} />{utilisateur.entreprise}</span>
          <nav className="nav-barre" aria-label="Navigation principale">
            <NavLink to="/projets"><Dossier taille={18} /><span>Projets</span></NavLink>
            <NavLink to="/abonnement"><Etiquette taille={18} /><span>Abonnement</span></NavLink>
            {utilisateur.admin && <NavLink to="/admin"><Bouclier taille={18} /><span>Administration</span></NavLink>}
          </nav>
          <span className="espace" />
          <div className="utilisateur">
            <span className="avatar" aria-hidden>{initiales(utilisateur.nom)}</span>
            <span className="utilisateur-texte">
              <strong>{utilisateur.nom}</strong>
              <small>{utilisateur.email}</small>
            </span>
          </div>
          <button className="btn-barre" onClick={deconnexion} title="Se déconnecter">
            <Sortie taille={20} /><span>Se déconnecter</span>
          </button>
        </div>
      </header>
      <BandeauAbonnement />
      <main className="contenu">
        <Routes>
          <Route path="/projets" element={<Projets />} />
          <Route path="/projets/:id" element={<ProjetPage />} />
          <Route path="/abonnement" element={<AbonnementPage />} />
          {utilisateur.admin && <Route path="/admin" element={<Admin />} />}
          <Route path="*" element={<Navigate to="/projets" replace />} />
        </Routes>
      </main>
      <footer className="pied-app">
        <span><strong>MÉTRIX<span className="ia">IA</span></strong> — le métré intelligent, du plan au chiffrage</span>
        <span>
          Outil d'aide à la décision, validation métier requise <i>•</i>{' '}
          <a href="https://www.m2nlinksolutions.com/" target="_blank" rel="noopener noreferrer">M2N Link Solutions</a>
        </span>
      </footer>
    </div>
  )
}
