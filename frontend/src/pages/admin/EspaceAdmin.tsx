import { useQuery } from '@tanstack/react-query'
import { Link, Navigate, NavLink, Route, Routes, useNavigate } from 'react-router-dom'
import { get } from '../../api'
import { useAuth } from '../../auth'
import { initiales } from '../../format'
import { Bascule, Bouclier, Cadenas, Personnes, Sortie, Tuiles } from '../../components/Icones'
import Logo from '../../components/Logo'
import type { ListeAdmin } from '../../types'
import MonCompte from '../MonCompte'
import Clients from './Clients'
import TableauDeBord from './TableauDeBord'

/** Espace d'administration de la plateforme : navigation latérale, distincte de l'espace client. */
export default function EspaceAdmin() {
  const { utilisateur, deconnexion } = useAuth()
  const navigate = useNavigate()
  // Même requête que la page Clients : le compteur se met à jour avec elle.
  const liste = useQuery({ queryKey: ['admin-entreprises'], queryFn: () => get<ListeAdmin>('/admin/entreprises') })
  const aValider = liste.data?.indicateurs.a_valider ?? 0
  if (!utilisateur) return null

  return (
    <div className="admin">
      <aside className="admin-cote">
        <Link to="/admin" className="admin-marque" aria-label="MÉTRIXIA — tableau de bord">
          <Logo sombre taille={34} />
        </Link>
        <span className="admin-etiquette"><Bouclier taille={16} />Administration</span>

        <nav className="admin-nav" aria-label="Administration">
          <NavLink to="/admin" end><Tuiles taille={20} /><span>Tableau de bord</span></NavLink>
          <NavLink to="/admin/clients">
            <Personnes taille={20} /><span>Clients et abonnements</span>
            {aValider > 0 && <span className="compteur-nav" title={`${aValider} inscription(s) à valider`}>{aValider}</span>}
          </NavLink>
          <NavLink to="/admin/compte"><Cadenas taille={20} /><span>Mon compte</span></NavLink>
        </nav>

        <span className="espace" />

        <Link to="/projets" className="admin-bascule">
          <Bascule taille={20} />
          <span><strong>Espace client</strong><small>Mes projets, métrés et DQE</small></span>
        </Link>

        <div className="admin-utilisateur">
          <span className="avatar" aria-hidden>{initiales(utilisateur.nom)}</span>
          <Link to="/admin/compte" className="utilisateur-texte" title="Mon compte : changer mon mot de passe">
            <strong>{utilisateur.nom}</strong>
            <small>{utilisateur.email}</small>
          </Link>
          <button className="btn-barre btn-carre" onClick={() => { deconnexion(); navigate('/', { replace: true }) }}
            title="Se déconnecter" aria-label="Se déconnecter">
            <Sortie taille={18} />
          </button>
        </div>
      </aside>

      <div className="admin-principal">
        <main className="admin-contenu">
          <Routes>
            <Route index element={<TableauDeBord />} />
            <Route path="clients" element={<Clients />} />
            <Route path="compte" element={<MonCompte />} />
            <Route path="*" element={<Navigate to="/admin" replace />} />
          </Routes>
        </main>
        <footer className="pied-app">
          <span><strong>MÉTRIX<span className="ia">IA</span></strong> — administration de la plateforme</span>
          <a href="https://www.m2nlinksolutions.com/" target="_blank" rel="noopener noreferrer">M2N Link Solutions</a>
        </footer>
      </div>
    </div>
  )
}
