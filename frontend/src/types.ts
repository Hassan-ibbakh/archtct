// Types des réponses de l'API (voir backend/app/schemas.py et le moteur agent_metre).

export interface Utilisateur {
  id: number
  email: string
  nom: string
  entreprise_id: number
  entreprise: string
  admin?: boolean
}

export interface Coordonnees {
  nom: string
  ice: string
  adresse: string
  ville: string
  telephone: string
}

export interface Compte {
  utilisateur: Utilisateur
  entreprise: Coordonnees
}

export interface Sante {
  statut: string
  ocr_disponible: boolean
  base: string
  stockage: 'local' | 'supabase'
  televersement_direct: boolean
  taille_max_mo: number
  email_disponible?: boolean
}

export interface Projet {
  id: number
  nom: string
  description: string
  cree_le: string
  modifie_le: string
  nb_documents: number
  derniere_analyse: StatutAnalyse | null
}

export interface DocumentPlan {
  id: number
  nom: string
  taille: number
  nb_pages: number
  cree_le: string
}

export type StatutAnalyse = 'en_attente' | 'en_cours' | 'terminee' | 'erreur' | 'annulee'

export interface Analyse {
  id: number
  statut: StatutAnalyse
  message: string
  pages_traitees: number
  pages_total: number
  cree_le: string
  termine_le: string | null
}

export interface PageLue {
  fichier: string
  page: number
  type: string
  lecture: string
  reperes: string
  avertissement: string
}

export interface SemelleLue {
  repere: string
  a: number | null
  b: number | null
  h: number | null
  nombre?: number | null
  comptage_graphique?: number | null
  comptage_lecture?: 'OCR' | 'VECTORIEL' | null
  volume_indicatif?: number | null
  volume_total?: number | null
  statut: string
  source: string
  preuve?: string
}

export interface QuantiteLue {
  poste: string
  quantite: number
  unite: string
  fichier: string
  page: number
  preuve: string
}

export interface ResultatAnalyse {
  analyse_id: number
  termine_le: string
  ocr_disponible: boolean
  pages: PageLue[]
  semelles: SemelleLue[]
  quantites_lues: QuantiteLue[]
  indices: { fichier: string; page: number; nature: string; notations: string }[]
}

export interface Colonne {
  cle: string
  libelle: string
  type: string // txt | int | num | num0 | choix:a|b
}

export interface Categorie {
  cle: string
  titre: string
  poste: string
  aide: string
  colonnes: Colonne[]
}

export interface Parametre {
  cle: string
  libelle: string
  type: string // num | num0 | bool
  exemple: string
}

export interface Referentiel {
  postes: { nom: string; unite: string }[]
  categories: Categorie[]
  parametres: Parametre[]
}

export type Ligne = Record<string, string>

export interface DonneesMetre {
  version: number
  parametres: Record<string, string>
  sans_objet: string[]
  [categorie: string]: unknown
}

export interface CalculMetre {
  postes: Record<string, { quantite: number | null; etat: string; lignes: number; manque: string[] }>
  detail: { poste: string; categorie: string; ligne: number; designation: string; formule: string; quantite: number; unite: string }[]
  erreurs: { categorie: string; ligne: number; message: string }[]
  beton_par_categorie?: Record<string, number>
}

export interface ReponseMetre {
  donnees: DonneesMetre
  calcul: CalculMetre
  indices?: Record<string, string>
  ajoutees?: number
}

export interface LigneDqe {
  designation: string
  unite: string
  quantite: number | null
  prix_unitaire: number | null
  montant: number | null
  etat: string
  manque?: string
  source: string
  mode: '' | 'analyse' | 'assiste' | 'sans_objet'
}

export interface Dqe {
  lignes: LigneDqe[]
  resume: {
    n_postes: number
    n_quantites: number
    n_chiffres: number
    sous_total: number | null
    sans_pu: string[]
    sans_quantite: string[]
    complet: boolean
    total_si_complet: number | null
  }
}

export interface Audit {
  pages: number
  fichiers: number
  postes_quantifiables: number
  postes_non_quantifiables: number
  sous_total_partiel: number | null
  lignes: { poste: string; unite: string; statut: string; quantite: number | null; donnees_lues: string; manque: string; action: string; sources: string }[]
  note: string
  texte: string
}

// ------------------------------------------------------------ abonnements
export type StatutAbonnement = 'en_attente' | 'essai' | 'actif' | 'expire' | 'suspendu'

export interface Offre {
  code: string
  nom: string
  public: string
  description: string
  prix_mensuel_ht: number | null
  prix_annuel_ht: number | null
  projets_max: number | null
  pages_par_mois: number
}

export interface EtatAbonnement {
  statut: StatutAbonnement
  acces: boolean
  offre: string
  nom_offre: string
  periodicite: '' | 'mensuel' | 'annuel'
  debut: string | null
  fin: string | null
  jours_restants: number | null
  message: string
  motif_suspension: string
  pages_mois: number
  pages_max: number | null
  projets: number
  projets_max: number | null
}

export interface Paiement {
  id: number
  montant_ttc: number
  mode: string
  date_paiement: string
  reference: string
  numero_facture: string
  offre: string
  nom_offre: string
  periodicite: string
  periode_debut: string | null
  periode_fin: string | null
  cree_le: string
}

export interface Catalogue {
  tva: number
  essai: Offre
  offres: Offre[]
}

export interface MonAbonnement extends Catalogue {
  etat: EtatAbonnement
  paiements: Paiement[]
  controle: boolean
}

export interface EntrepriseAdmin {
  id: number
  nom: string
  inscrite_le: string
  admin: boolean
  utilisateur: { nom: string; email: string } | null
  coordonnees: Omit<Coordonnees, 'nom'>
  etat: EtatAbonnement
  dernier_paiement: Paiement | null
}

export interface ListeAdmin extends Catalogue {
  entreprises: EntrepriseAdmin[]
  indicateurs: { a_valider: number; essais: number; actifs: number; expirent_7j: number; encaisse_mois_ttc: number }
}

export interface DetailAdmin extends EntrepriseAdmin {
  paiements: Paiement[]
  consommation: { mois: string; pages: number; analyses: number }[]
}

export interface TableauDeBord {
  indicateurs: ListeAdmin['indicateurs'] & {
    clients: number
    encaisse_annee_ttc: number
    revenu_mensuel_ht: number
    pages_mois: number
    analyses_mois: number
    analyses_erreur_mois: number
    projets: number
  }
  statuts: Record<StatutAbonnement, number>
  offres: { code: string; nom: string; abonnes: number }[]
  revenus: { mois: string; montant_ttc: number }[]
  activite: { mois: string; pages: number; analyses: number }[]
  a_valider: EntrepriseAdmin[]
  echeances: EntrepriseAdmin[]
  inscriptions: EntrepriseAdmin[]
  derniers_paiements: (Paiement & { entreprise_id: number; entreprise: string })[]
}
