# site/

Le site public : lit `documents/<slug>/output.xml` (généré par le
pipeline Python à la racine du dépôt) et en fait des pages HTML lisibles,
article par article, où chaque disposition (article, alinéa, élément de
liste, visa, considérant, signature) est un « bloc » indépendamment
copiable, signalable et partageable en image.

Ce dossier ne connaît rien au pipeline au-delà de lire ses fichiers de
sortie : `src/`, `documents/` et `tests/` à la racine ne sont jamais
modifiés d'ici. `scripts/build-documents.mjs` se contente d'appeler
`python -m src.cli build documents/<slug>` en sous-processus avant que la
suite du build ne lise le résultat.

## Deux systèmes d'identifiants, volontairement séparés

Les eIds du pipeline (`art_2`, `tit_1__chp_I__art_14`, ...) restent la
seule ancre stable et citable publiquement, protégée par `eids.lock` — ce
dossier ne les recalcule jamais. Mais un simple alinéa (`<p>` sans liste)
n'a pas d'eId propre côté pipeline : seul l'article entier en a un. Le
site calcule donc lui-même un identifiant synthétique par alinéa
(`art_2__content__p3`, voir `lib/subids.js`), uniquement pour ses propres
liens profonds et cartes de partage — recalculable à volonté, sans aucune
conséquence sur `eids.lock` ni sur les URIs FRBR publiées.

## Lancer le site en local

```
cd site
bun install
bun run build     # documents -> output.xml, bundle des cartes, Eleventy, Pagefind
bun run serve     # Eleventy en mode --serve, sans le bundle de cartes/la recherche
```

`bun run build` nécessite un Python 3.11+ avec `lxml`/`PyYAML` installés
(`pip install -e .` depuis la racine du dépôt) — c'est lui qui régénère
`output.xml`/`tree.json` avant que le reste ne les lise.

## Organisation

- `lib/` — la couche de données pure, sans dépendance à Eleventy ni à
  Node (aucun `fs`/`Buffer`), testée seule (`bun test`) et partagée avec
  le navigateur : `akn-parser.js` (XML -> arbre JS), `subids.js`
  (identifiants synthétiques d'alinéa), `citation-label.js`
  (« Art. 2, alinéa 3 »), `provenance-zip.js` (retrouve la ligne exacte de
  `transcription.txt` derrière un bloc, en comparant `output.xml` et
  `tree.json`), `issue-url.js` (construit le lien pré-rempli vers le
  modèle d'issue GitHub), `card-layout.js` (le contenu d'une carte de
  partage — texte tronqué, hauteur, badge de statut — sans rien qui soit
  spécifique à Node ou au navigateur).
- `scripts/build-documents.mjs` — la liste des documents publiés (à la
  main, volontairement : un `meta.yaml` inachevé dans un dossier non
  listé ici ne peut pas casser le reste du site).
- `scripts/build-card-bundle.mjs` — regroupe `src/assets/js/card.js`
  (satori + `@resvg/resvg-wasm`) en un seul module autonome via esbuild,
  et copie les binaires `.wasm` nécessaires. Un vrai bundler n'est
  nécessaire que pour ce module précis : satori dépend d'harfbuzzjs pour
  la mise en forme du texte, qui garde des imports à spécificateur nu
  même dans son build `dist/` — le reste du site reste du HTML/CSS/JS
  brut, sans bundler.
- `src/` — gabarits Eleventy (Nunjucks) et données globales
  (`src/_data/`).

### Les images de partage sont générées côté navigateur, pas à la publication

Aucune carte n'est pré-générée au moment du build : sur un corpus de
centaines d'articles, ça ferait des centaines d'images sur le disque
pour la plupart jamais téléchargées. `src/assets/js/card.js` — chargé
paresseusement, seulement au premier clic sur « Partager en image » —
fait tourner satori et `@resvg/resvg-wasm` directement dans le
navigateur de la personne qui visite le site, à partir des attributs
`data-*` déjà rendus sur le bloc (jamais un nouveau passage par
`akn-parser.js`). Rien n'est stocké nulle part.

Un code QR reste, lui, généré à la publication (`lib/qr.js`, dans
`src/_data/documents.js`) : quelques Ko de SVG intégré par bloc, sans
commune mesure avec le coût disque d'une carte rasterisée — ça ne
justifie pas de porter aussi le paquet `qrcode` côté navigateur.

## Documents publiés

Ajouter un document au site : une ligne dans le tableau `DOCUMENTS` de
`scripts/build-documents.mjs`. Deux entrées existent aujourd'hui :

- `2026-06-02-decret-etat-urgence` — le seul texte réel actuellement
  public. Son `meta.yaml` est encore `transcription.status: brute`
  (personne ne l'a relu contre le scan) : le site l'affiche quand même,
  avec le badge « BRUTE — NON RELUE » bien visible plutôt que de le
  cacher — c'est exactement la fonctionnalité de statut de transcription
  à l'épreuve.
- `exemple-decret` — pas un vrai texte (voir
  `documents/exemple-decret/README.md`) : construit pour de vrai (donc
  visitable sur `/documents/exemple-decret/`) mais exclu de la navigation
  et de la recherche par `src/_data/documents.js`.

Pensez aussi à ajouter le nouveau slug aux options du champ `document`
dans `.github/ISSUE_TEMPLATE/erreur-transcription.yml` : c'est un menu
déroulant à mise à jour manuelle (choix délibéré, voir le commentaire
dans ce fichier), pas une liste dérivée automatiquement de ce tableau.

## Hors périmètre pour l'instant

Les références croisées, l'incrustation du scan derrière chaque bloc
(via les coordonnées hOCR) et un emplacement de traduction en kreyòl ne
sont pas construits ici : aucun des deux premiers n'a son prérequis côté
pipeline (pas de résolution de références, pas de lien hOCR -> eId), et
le troisième n'était simplement pas la priorité de cette première
version fonctionnelle.
