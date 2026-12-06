# Améliorations de la lecture des plans scannés

Décembre 2026. En ligne sur https://agent-metre-gros-oeuvre.vercel.app.

## Le problème

Sur un plan de fondations **scanné**, l'application comptait mal les repères de semelles (S1, S3…). Elle en
oubliait beaucoup, en inventait parfois (S35, S65, qui n'existent pas sur le plan), et pré-remplissait ces nombres
dans le métré.

Les dimensions lues dans le tableau des semelles étaient justes. Mais le volume de béton dépend aussi du nombre de
semelles. Un nombre faux pré-rempli pouvait donc passer inaperçu et fausser le métré.

Les **PDF vectoriels** (exportés directement depuis le logiciel de dessin) n'étaient pas concernés : leur
lecture était déjà exacte, et elle reste inchangée.

## Ce qui a changé

### 1. Les faux repères sont écartés

Sur un plan scanné, un repère qui n'existe pas dans le tableau des semelles est une erreur de lecture. Par exemple,
« S6 » à côté d'un « 4 » devient « S64 ». Ce repère n'est plus compté. Il reste mentionné dans l'avertissement de
la page, pour que le métreur puisse vérifier :

> Repères écartés du comptage (absents du tableau des semelles lu) : S64 (1)

Les plans vectoriels ne sont pas filtrés. Un repère sans dimensions y est une vraie lacune du dossier, signalée par
l'audit.

### 2. Les repères sont relus un par un

La plupart des repères manqués l'étaient pour deux raisons :

- **le chiffre 1 lu comme une lettre** : « S1 » était lu « Sl » ou « SI » ;
- **un repère posé sur un trait du dessin**, ou collé à un trait ou à un texte voisin.

L'application fait maintenant une seconde lecture des plans de fondations scannés :

1. elle efface les traits du dessin ;
2. elle repère les petits groupes de lettres de la taille d'un repère ;
3. elle relit chaque groupe seul.

« Sl » et « SI » y sont corrigés en S1. Cette correction ne s'applique qu'à ces petits groupes isolés : le mot
« SI » d'une note (« SI NÉCESSAIRE ») n'est jamais transformé.

Cette seconde lecture ajoute environ 5 secondes par plan de fondations.

### 3. Un nombre lu sur un scan est à confirmer

Un nombre compté sur un plan scanné n'est **plus pré-rempli** dans le métré. Après « Reprendre les semelles lues
sur les plans », chaque ligne affiche le nombre lu et un bouton pour le confirmer :

| Repère | Nombre | A (m) | B (m) | H (m) |
|---|---|---|---|---|
| S1 | `lu : 4 ?` **[Confirmer 4]** | 1 | 1 | 0,35 |

Un message au-dessus du tableau rappelle combien de nombres restent à confirmer.

**Ce que fait le métreur :** il vérifie chaque nombre sur le plan, puis clique « Confirmer » si le nombre est
juste, ou saisit le bon nombre.

Tant qu'un nombre n'est pas confirmé, la ligne n'entre pas dans le calcul et le total ne s'affiche pas. Le
métreur ne peut donc plus valider un mauvais nombre sans l'avoir vu.

Les nombres lus sur un PDF vectoriel restent pré-remplis, comme avant.

## Résultats mesurés en ligne

Repères de semelles comptés justes sur le plan de fondations :

| Plan | Avant | Après | Nombres faux proposés |
|---|---|---|---|
| Plan d'essai scanné (`exemples/PLANS_TEST_SCANNE.pdf`) | 12/16 (mesuré sur PC) | **16/16** | aucun |
| LOT 35 scanné à 300 dpi | 7/18, plus 2 faux repères (S35, S65) | **16/18**, aucun faux repère | aucun |
| LOT 35 scanné à 200 dpi | non mesuré | 8/18 comptés, 8 autres lus mais écartés (voir limites) | aucun |
| PDF vectoriels | 18/18 et 16/16 | inchangé | aucun |

Sur LOT 35 à 300 dpi, il manque S4 et S5. Leurs lignes affichent « Nombre manquant » : le métreur les compte et les
saisit lui-même.

## Limites connues

- **Scans à 200 dpi.** À cette résolution, le tableau des semelles de LOT 35 n'est lu qu'à moitié (4 semelles
  sur 8). Les repères S6, S8 et S9 sont bien lus sur le plan, mais écartés parce qu'ils manquent dans le tableau
  lu. L'avertissement de la page les cite. **Conseil : scanner les plans à 300 dpi.**
- **Repères sur des hachures.** Un repère posé sur une zone hachurée est encore souvent manqué.
- **Scans réels non testés.** Les scans mesurés sont propres, fabriqués à partir des PDF. Un vrai scan ou une
  photocopie (légère rotation, taches, tampons) peut donner de moins bons résultats. Le prochain test utile est
  un vrai scan.

## Pour les développeurs

- Lecture : `relire_reperes`, `_reperes_image`, `_mots_par_lettres`, `_lire_groupe`, `fusionner_reperes` et
  `filtrer_reperes_scannes` dans `backend/agent_metre/lecture/analyse_automatique.py`.
- Comptage : `rapprocher_semelles` dans `backend/agent_metre/lecture/moteur_bet_general.py` ajoute
  `comptage_lecture` (`OCR` ou `VECTORIEL`).
- Métré : `depuis_analyse` dans `backend/agent_metre/calcul/metre_assiste.py` place un nombre OCR dans le champ
  `nombre_lu` d'une ligne de semelle, au lieu de `nombre`. Ce champ est conservé par `normaliser` et ignoré par
  le calcul.
- Interface : bouton « Confirmer » dans `frontend/src/components/TableEditable.tsx`, message dans `Metre.tsx`.
- Tests : `backend/tests/test_lecture_scan.py` (22 tests, dont le parcours complet de l'API sur le plan d'essai
  scanné).
