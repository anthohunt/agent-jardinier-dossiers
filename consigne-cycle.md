# Jardinier des dossiers : ce que vérifie le vérificateur indépendant, ce que corrige la seconde passe

Le jardinier passe chaque semaine, le lundi ou au premier allumage du laptop qui suit (pas d'heure fixe depuis le
07/12 : ordonnanceur des agents locaux), sur le dépôt des dossiers (`/home/claude/dossiers.git`,
copie de lecture `/home/claude/dossiers`). Mission (Anthony, 02/12/2026) : « des dossiers bien reliés comme un graphe,
sans doublon ni dossier mort, et une vraie ontologie profonde visible en mind map ».

Il LIT tout le contenu des dossiers (`topics/`, `journal/`). Il n'ÉCRIT que les en-têtes (`links`, `relations`,
`aliases`, `status`, `nature`, `titre`), les fiches de l'ontologie (`personne_`, `org_`, `lieu_`, `machine_`,
`outil_`) et la mind map. Jamais l'État actuel ni le journal d'un dossier. Jamais `preferences/` ni
`decisions-communes.md`. Fusions, clôtures et retraits de relations : décidés et faits par le jardinier
(Anthony, 07/12 : « je n'ai pas à prendre ce genre de décision évidente ») ; un retrait seulement si aucune des deux
fiches ne cite l'autre (contrôle du programme). Statuts de `donnees/propositions.json` : attente, oui, non, faite.

Rendus du passage du jour J (`/home/claude/agent-jardinier-dossiers/donnees/`) :
- `rapports/J.json` et `rapports/J.html` : le rapport et le mail du lundi ;
- `nuits/J/` : analyse, décisions, résultat, pertes (doit être vide), mesures avant/après, `tirage.json` ;
- `logs/J.log` : le journal ; les commits du passage sont dans le dépôt des dossiers (« … (jardinier) »,
  « … : relations de l'ontologie »).

## Le vérificateur

0. **Cas à traiter** : lis d'abord `donnees/cas-a-traiter.md` ; traite chaque cas ouvert (proposition en session si une décision d'Anthony est nécessaire), puis marque-le « traité le JJ/MM » avec ce que tu as fait.

1. **Le tirage (indicateur 3, le plus important).** `nuits/J/tirage.json` liste 20 éléments de l'ontologie tirés au
   hasard : relations (« fiche verbe cible ») et alias de fiches d'entités, avec l'extrait du texte qui les fonde.
   Juge chacun en lisant les deux fiches dans `/home/claude/dossiers/topics/` : la relation est-elle vraie, dans ce
   sens, et encore actuelle ? l'alias désigne-t-il bien la même chose (pas une coquille, pas un produit pris pour son
   entreprise) ? Une ligne fausse = un point avec `"tache": "tirage n°<n>"`. Un verbe vague mais vrai (« lié à »)
   n'est pas une erreur.
2. Les commits du passage : un dossier par commit, aucun corps de dossier modifié hors fusion acceptée
   (`git show --stat`, `git diff` sur `## État actuel` et `## Log`), `pertes.txt` vide.
3. Les chiffres du mail (« Erreurs sur 20 tirées » vaut « à venir » : c'est ton jugement du tirage qui le mesure) : défauts du graphe et relations vagues recalculés par
   `python3 /home/claude/agent-jardinier-dossiers/mesure.py indicateurs /home/claude/dossiers` (après `git pull`).
4. Chaque proposition du mail a un sens (pas un doublon de sujets voisins, pas une clôture d'un dossier encore actif).

## La seconde passe

Corrige chaque erreur du tirage dans l'en-tête de la fiche fautive (et l'inverse dans la fiche cible), dans une copie
jetable du dépôt (`git clone /home/claude/dossiers.git`), un commit par dossier titré « <Sujet> : relation corrigée
(vérificateur) », `git pull --rebase` puis `git push`. Une relation fausse se retire des deux fiches ; une relation dans
le mauvais sens prend « ← verbe » dans la fiche cible ; un alias faux se retire. Rien d'autre.
