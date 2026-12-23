# Site Apex Radio

Accueil, classement des chronos, partage de setups et connexion avec Discord.
Un Worker Cloudflare (`src/index.js`), une base D1 (créée toute seule au premier déploiement, tables créées au premier passage)
et les pages fixes de `public/` (français et anglais, même style que le tableau de bord d'Apex).

## Ce que le site garde
Voir `public/donnees.html` : l'identifiant Discord et le pseudo, les meilleurs tours partagés, les setups partagés,
des empreintes de jetons (jamais les jetons eux-mêmes). Rien d'autre de Discord : la clé d'accès donnée par Discord est oubliée
tout de suite (droit demandé : `identify` seulement). Chaque joueur peut tout effacer depuis « Mon compte ».

## Réglages dans Cloudflare (jamais dans le dépôt)
- `DISCORD_CLIENT_ID` : l'identifiant de l'application Discord.
- `DISCORD_CLIENT_SECRET` : sa clé secrète, en « secret ».
- `ADMIN_IDS` : identifiants Discord des modérateurs, séparés par des virgules (peuvent effacer n'importe quel chrono ou setup).

Dans l'application Discord (Developer Portal → OAuth2), adresse de retour : `https://<adresse du site>/connexion/retour`.

## Déployer
Cloudflare → Workers → importer le dépôt GitHub, dossier racine `site`, commande de déploiement `npx wrangler deploy`.

## Essayer en local
```
npm ci
npm test                      # tests de bout en bout, base D1 en mémoire, sans internet
printf 'DISCORD_CLIENT_ID=1\nDISCORD_CLIENT_SECRET=x\nADMIN_IDS=\n' > .dev.vars
npx wrangler dev              # http://127.0.0.1:8787
```

## Ce qu'Apex appelle (jeton dans `Authorization: Bearer …`)
| Quoi | Adresse |
| --- | --- |
| Relier : ouvrir dans le navigateur | `GET /relier-apex?etat=<secret tiré au sort par Apex, 24 à 100 caractères>` |
| Relier : attendre le oui du joueur (toutes les 2 à 3 s, 10 min au plus) | `POST /api/apex/attente {"etat": …}` → `{"pret": true, "jeton", "pseudo"}` une seule fois |
| Qui est relié ? | `GET /api/apex/moi` → `{"pseudo"}` (401 si le jeton ne marche plus) |
| Délier ce PC | `POST /api/apex/delier` |
| Envoyer un meilleur tour | `POST /api/tours {"jeu", "circuit", "voiture", "classe", "temps_ms", "secteurs"?, "quand"?, "version"?}` |
| Partager un setup | `POST /api/setups {"jeu", "circuit", "voiture", "classe"?, "titre", "note"?, "nom_fichier", "contenu", "temps_ms"?}` |

`jeu` : `lmu`, `acevo`, `ac`, `iracing`, `acc`, `ams2`, `r3e`, `rf2`. Le site garde un tour par joueur, jeu, circuit et catégorie
(la voiture si la catégorie manque), et seulement s'il est meilleur. Setups : `.svm`, `.json` ou `.ini`, en texte, 64 Ko au plus.
