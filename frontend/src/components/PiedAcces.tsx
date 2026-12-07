/** Pied des pages ouvertes sans connexion : éditeur (lien vers son site) et mention d'usage. */
export default function PiedAcces() {
  return (
    <footer className="pied-acces">
      <a href="https://www.m2nlinksolutions.com/" target="_blank" rel="noopener noreferrer" className="lien-editeur">
        M2N Link Solutions
      </a>
      <span>Outil d'aide à la décision <i>•</i> Validation métier requise</span>
    </footer>
  )
}
