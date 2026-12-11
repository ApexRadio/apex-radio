# État du projet / Project status

À tenir à jour (daté). Les règles durables vont dans CLAUDE.md, l'historique des versions dans CHANGELOG.md.

## 08/12/2026
- Version 1.5.4 en préparation (pas encore publiée) : overlays en jeu (8 blocs), nouveau logo, relais auto-off, réglages simplifiés,
  et radio moins bavarde (`sobriete.py`). Lignes de CHANGELOG à ajouter au moment du `just bump 1.5.4` :
  - 🇫🇷 Seul dans ta catégorie (ex. Camaro « Innovative ») : positions et écarts comptés au général (plus de « P1, tu es en tête » au milieu du peloton). Phrases coupées par le spotter redites seulement si à peine commencées. Remarques « pour le garage » gardées pour le bilan d'après-course.
  - 🇬🇧 Alone in your class: positions and gaps use the overall order. Garage remarks wait for the post-race summary.
  - 🇫🇷 Mot de fin selon ta course (places gagnées ou perdues, podium, course agitée) ; « premier tour propre » seulement sans contact ni sortie ; conso inconnue en course : Apex la mesure pendant les premiers tours ; « freins froids » une seule fois ; overlay pneus sans « −273° » au garage. Indianapolis : numéros de virages officiels. AC EVO : le free roam met Apex en pause. Overlays : plus dans Alt+Tab, un bloc décoché se ferme. Plus d'option drapeaux jaunes (le danger réel est toujours dit).
  - 🇫🇷 En course, radio de pro : pas de cours de pilotage (gardés pour les essais), phrases raccourcies (« Record perso, 1 minute 29,67 », « Contact, pas de dégâts »). Reconnaissance : « Écart avec P11 », « pourcentage de dégâts », « temps de qualif » mieux compris ; « bien joué » reçoit un merci au lieu de « pas compris ».
  - 🇫🇷 Watkins Glen : le 90, les Esses, l'Inner Loop, l'Outer Loop, le Toe, le Heel, le dernier virage. En course, plus de conseils de trajectoire (« va chercher le vibreur ») ; plus d'écart « 9 s par tour » après un arrêt ou des dégâts ; phrase coupée par le spotter redite seulement si à peine commencée.
  - 🇬🇧 Finish message matches your race; "clean first lap" only without contact or off; unknown fuel use measured in the first race laps; overlays out of Alt+Tab; AC EVO free roam pauses Apex.
  - 🇫🇷 **Radio comme un vrai ingé** : environ 3 fois moins de phrases en course. Plus de « reste concentré » pour meubler, trafic multiclasse toutes les 4 minutes au plus, drapeaux jaunes seulement s'il y a une voiture arrêtée devant toi, conseils de pilotage une seule fois par relais, plus de « Petite info » devant chaque phrase. Les urgences (spotter, box, dégâts, danger) passent toujours.
  - 🇬🇧 **Radio like a real engineer**: about 3 times fewer calls in races. No more filler, multiclass traffic every 4 minutes at most, yellow flags only when a car is stopped ahead of you, driving tips once per stint. Urgent calls always get through.
  - 🇫🇷 **Encouragements** : simplement Oui ou Non.
  - 🇬🇧 **Encouragement**: simply On or Off.

## 01/12/2026
- Dernière version publiée : **1.5.2**.
- Outils de qualité (phase 0), en deux PR empilées :
  1. `chore/pyproject-justfile` : pyproject + uv, justfile, premier test, CI ; ruff prévient sans bloquer.
  2. `chore/ruff-blocking` (part de la 1) : corrections ruff, formatage de tout le code, ruff bloquant, hooks Claude.
     Le formatage touche 46 fichiers : fusionner vite, avant d'autres gros changements.
- Branches distantes avec du travail pas fusionné sur main :
  - `test-iracing` (33 commits) : à reformater (`just fmt`) avant de la fusionner, pour éviter les conflits.
  - `apercus` (2), `test-1.2.3` (2), `test-acevo` (1) : à fusionner ou supprimer.
  - Toutes les autres branches `test-*`, `v1.*`, `voix-*`, `correctif-*` sont déjà dans main : supprimables.
- À confirmer par Laurent (reste à faire noté le 14/11, peut-être déjà fait) : course de test des touches Stream Deck
  Voiture/Aides/Tchat, durée du démarreur (1,5 s), dossier Caméras du profil.
