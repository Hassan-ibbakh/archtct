import { Link, Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Logo from './components/Logo'
import Abonnements from './pages/Abonnements'
import Connexion from './pages/Connexion'
import Projets from './pages/Projets'
import ProjetPage from './pages/Projet'

export default function App() {
  const { utilisateur, chargement, deconnexion } = useAuth()
  if (chargement) return <div className="centre muted">Chargement…</div>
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
        <Link to="/projets" className="marque">
          <Logo taille={32} />
          <small className="marque-entreprise">{utilisateur.entreprise}</small>
        </Link>
        <div className="barre-droite">
          <span className="muted">{utilisateur.nom}</span>
          <button className="btn btn-lien" onClick={deconnexion}>Se déconnecter</button>
        </div>
      </header>
      <main className="contenu">
        <Routes>
          <Route path="/projets" element={<Projets />} />
          <Route path="/projets/:id" element={<ProjetPage />} />
          <Route path="*" element={<Navigate to="/projets" replace />} />
        </Routes>
      </main>
    </div>
  )
}
