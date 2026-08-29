# exemple-decret/

Ce dossier n'est **pas** un vrai document légal : le texte de
`transcription.txt` est entièrement inventé, et il n'y a pas de
`source.pdf` (rien n'a été scanné). Il sert uniquement de référence
visuelle : à quoi ressemble un dossier une fois le pipeline mené à
son terme, avec un `meta.yaml` intégralement complété (pas un seul
`TODO`) et un `output.xml`/`eids.lock` réellement produits par
`bin/build`.

C'est pour ça que son nom ne suit pas la convention
`AAAA-MM-JJ-<type>-<slug>/` décrite dans `documents/README.md` :
cette convention encode des informations réelles de publication
(date au Journal Officiel, type de texte) que ce dossier n'a pas
puisqu'il n'a jamais été publié nulle part.

À consulter dans l'ordre pour comprendre le format :

1. `meta.yaml` -- chaque champ est commenté pour expliquer ce qu'il
   représente et d'où il vient normalement (la plupart via
   `parsepdf`, jamais à la main).
2. `transcription.txt` -- illustre l'imbrication TITRE/CHAPITRE, une
   liste imbriquée (`1° / 2° -> a), b)`), un passage marqué illisible
   (`[[*peut-être « ... »*]]`), un article inséré après coup avec une
   numérotation décimale (`Article 2.1.-`), et le bloc de clôture avec
   signatures.
3. `output.xml` -- le résultat exact de `bin/build` sur les deux
   fichiers ci-dessus, sans aucune retouche manuelle.

Si vous relancez `bin/build documents/exemple-decret`, la sortie doit
être strictement identique à celle déjà commitée (aucun eId ajouté ou
retiré) : c'est un bon moyen de vérifier que votre environnement
fonctionne avant de toucher à un vrai document.

Pour un exemple exercé automatiquement par la suite de tests,
voir plutôt `tests/fixtures/fixture-decret/`.
