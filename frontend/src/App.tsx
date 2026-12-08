import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { BandeauAbonnement } from './abonnement'
import { useAuth } from './auth'
import { initiales } from './format'
import { Batiment, Bouclier, Dossier, Etiquette, Profil, Sortie } from './components/Icones'
import Logo from './components/Logo'
import { Chargement } from './components/Ui'
import AbonnementPage from './pages/Abonnement'
import Abonnements from './pages/Abonnements'
import EspaceAdmin from './pages/admin/EspaceAdmin'
import MonCompte from './pages/MonCompte'
import Connexion from './pages/Connexion'
import Projets from './pages/Projets'
import Reinitialiser from './pages/Reinitialiser'
import ProjetPage from './pages/Projet'

/**
 * Deux espaces derrière la même connexion :
 * - administration de la plateforme (/admin…), réservée aux administrateurs, qui y arrivent après connexion ;
 * - espace client (projets, métrés, abonnement), que l'administrateur peut aussi ouvrir.
 */
export default function App() {
  const { utilisateur, chargement } = useAuth()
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
    <Routes>
      {utilisateur.admin && <Route path="/admin/*" element={<EspaceAdmin />} />}
      <Route path="*" element={<EspaceClient />} />
    </Routes>
  )
}

function EspaceClient() {
  const { utilisateur, deconnexion } = useAuth()
  const navigate = useNavigate()
  if (!utilisateur) return null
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
            <NavLink to="/compte"><Profil taille={18} /><span>Mon compte</span></NavLink>
          </nav>
          <span className="espace" />
          {utilisateur.admin && (
            <Link to="/admin" className="btn-bascule" title="Revenir à l'administration de la plateforme">
              <Bouclier taille={18} /><span>Administration</span>
            </Link>
          )}
          <NavLink to="/compte" className="utilisateur" title="Mon compte">
            <span className="avatar" aria-hidden>{initiales(utilisateur.nom)}</span>
            <span className="utilisateur-texte">
              <strong>{utilisateur.nom}</strong>
              <small>{utilisateur.email}</small>
            </span>
          </NavLink>
          <button className="btn-barre" onClick={() => { deconnexion(); navigate('/', { replace: true }) }} title="Se déconnecter">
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
          <Route path="/compte" element={<MonCompte />} />
          {/* Après connexion (« / ») : l'administrateur arrive dans l'administration, le client dans ses projets. */}
          <Route path="*" element={<Navigate to={utilisateur.admin ? '/admin' : '/projets'} replace />} />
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
