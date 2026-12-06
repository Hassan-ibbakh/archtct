import { Link, Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Connexion from './pages/Connexion'
import Projets from './pages/Projets'
import ProjetPage from './pages/Projet'

export default function App() {
  const { utilisateur, chargement, deconnexion } = useAuth()
  if (chargement) return <div className="centre muted">Chargement…</div>
  if (!utilisateur) {
    return (
      <Routes>
        <Route path="*" element={<Connexion />} />
      </Routes>
    )
  }
  return (
    <div className="app">
      <header className="barre">
        <Link to="/projets" className="marque">
          <span className="logo" aria-hidden>▦</span>
          <span>
            <strong>Agent IA – Métré du gros œuvre</strong>
            <small>{utilisateur.entreprise}</small>
          </span>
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
