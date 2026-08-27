# Dwa Nou — pipeline scan → Akoma Ntoso

Transforme un scan de texte légal haïtien en XML Akoma Ntoso, avec une
étape de transcription humaine au milieu. Voir
[la spécification complète](#) (document de conception) pour le détail
architectural ; ce README couvre l'usage.

## Principe

Un seul artefact compte vraiment : **`transcription.txt`**, le texte
corrigé par un humain contre le scan. Tout ce qui vient avant (l'OCR) et
tout ce qui vient après (l'arbre, le XML) est dérivé et jetable.
`transcription.txt` est suivi par git et relu en revue ; les autres
fichiers du dossier `ocr/` et `tree.json` sont ignorés (sauf
`ocr/raw.txt`, gardé pour référence).

## Deux commandes

```
bin/parsepdf documents/<slug>/source.pdf [--lang fra] [--force]
bin/build documents/<slug> [--strict]
```

`parsepdf` prépare le scan, lance l'OCR, et écrit `transcription.txt`
(un brouillon à corriger) et `meta.yaml` (à compléter).
`build` retire l'en-tête, analyse le texte corrigé, génère le XML, et
le valide contre le schéma Akoma Ntoso 3.0.

Aucune autre commande n'est exposée : l'arbre intermédiaire
(`tree.json`) existe sur disque pour le débogage mais ne fait pas
partie du flux documenté.

## Installation

**Recommandé : Docker.** Aucune installation locale d'`ocrmypdf`, de
Tesseract ou de Ghostscript n'est nécessaire :

```
docker build -t dwanou-pipeline -f docker/Dockerfile .
```

`bin/parsepdf` et `bin/build` détectent l'image automatiquement et
l'utilisent. Sans Docker, ils retombent sur des binaires locaux et
disent précisément ce qui manque si ce n'est pas le cas.

Pour lancer `build` sans Docker, il suffit de Python 3.11+ avec `lxml`
et `PyYAML` (`pip install lxml PyYAML`, ou `pip install -e .`).

**PowerShell natif (pas Git Bash/WSL) :** utilisez `bin/parsepdf.ps1`
et `bin/build.ps1` à la place — mêmes arguments, même comportement
(Docker si l'image existe, sinon binaires locaux). Si PowerShell
refuse de les lancer avec une erreur du genre *"cannot be loaded
because running scripts is disabled on this system"*, c'est la
politique d'exécution par défaut de Windows ; contournez-la pour cet
appel précis avec :

```
powershell -ExecutionPolicy Bypass -File bin\parsepdf.ps1 documents\<slug>\source.pdf
```

Les chemins peuvent s'écrire avec `\` ou `/` indifféremment, y compris
à l'intérieur du conteneur Docker.

## Flux de travail

1. Placez le scan dans `documents/<slug>/source.pdf`.
2. `bin/parsepdf documents/<slug>/source.pdf`
   → écrit `transcription.txt` (brouillon OCR) et `meta.yaml` (à
   compléter : type, date, gazette, etc. — cherchez les `TODO`).
3. Corrigez `transcription.txt` mot à mot contre le scan original.
   Marquez tout passage illisible avec `[[*...*]]` (avec une
   supposition optionnelle : `[[*peut-être « ravitaillement »*]]`).
   Ne reformatez pas, ne recoupez pas les lignes : elles servent aux
   signalements d'erreur.
   Si le scan contient des pages étrangères au texte légal lui-même
   (encart publicitaire, article relié par erreur avec le décret,
   etc.), ne les transcrivez pas du tout : ce n'est pas un passage
   illisible à marquer avec `[[*...*]]`, c'est du contenu qui n'existe
   simplement pas pour `transcription.txt`.
4. Supprimez le bloc d'en-tête `///` en haut du fichier.
5. `bin/build documents/<slug>`
   → écrit `output.xml` et `eids.lock`, après validation complète.

Un désaccord dans la structure (fin de section sans contenu, article
qui commence au milieu d'une phrase, etc.) arrête `build` avec un
numéro de ligne et une question, plutôt que de deviner en silence.

## Signaler une erreur de transcription

Utilisez le modèle d'issue GitHub
(`.github/ISSUE_TEMPLATE/erreur-transcription.yml`) : indiquez la
disposition (`Art. 14, alinéa 2`, stable dans le temps, contrairement à
un numéro de ligne) et pointez la ligne avec l'ancre GitHub figée sur
un commit (`y` dans l'interface GitHub).

## Statut de transcription

Suivi dans `meta.yaml` (`transcription.status`) :

| Statut | Signification |
|---|---|
| `brute` | Sortie machine. Personne ne l'a relue. |
| `transcrite` | Un humain l'a relue contre le scan. |
| `verifiee` | Un second humain l'a confirmée. |

Un document contenant `[[*...*]]` est plafonné à `transcrite` — `build`
refuse un statut `verifiee` tant qu'un passage reste illisible.

## eIds et stabilité

Les eIds (`art_1`, `chp_II__sec_1__art_14`, ...) sont des URLs
publiques une fois publiées. `build` compare chaque génération contre
`eids.lock` : un eId qui disparaît ou change de forme arrête le build,
sauf alias explicite dans `meta.yaml` :

```yaml
eid_aliases:
  art_4__p_2: art_4__list_1__item_1   # correction du parseur, ancre préservée
```

## Statut de l'implémentation

Ce dépôt couvre les étapes 1 à 4 de l'ordre de construction prévu :
préparation OCR, lexer/arbre, génération AKN, validation + verrou
d'eId — "le minimum qui produit un fichier utilisable". Ce qui reste
délibérément hors de ce build (pas oublié — prévu pour plus tard) :

- **Injection d'ontologie** (étape 5) : `ontology/*.yaml` existe mais
  n'est pas encore branché. Aucun `refersTo` n'est jamais émis ; les
  signatures gardent le rôle et le nom en texte brut plutôt que
  d'utiliser `<role>`/`<person>`, qui exigent un `refersTo` résolu.
- **Passe de références croisées** (étape 6) : `l'article 1er`,
  `le Décret du ...` restent du texte brut, jamais des `<ref>`.
- **Provenance depuis le hOCR** (étape 7) : le hOCR est produit et
  conservé (`ocr/ocr.hocr`) — indispensable, il ne peut pas être
  reconstruit après coup — mais rien ne relie encore le texte de
  l'arbre à ses coordonnées sur la page scannée.

Simplifications connues, documentées dans le code là où elles
s'appliquent :

- Un marqueur de liste à une seule lettre qui est à la fois un chiffre
  romain valide et une lettre alphabétique ordinaire (`c`, `d`, `i`,
  `l`, `m`, `v`, `x`) est désambiguïsé par le contexte de la liste déjà
  ouverte ; le tout premier élément d'une liste imbriquée par défaut au
  romain (convention haïtienne `1° → a) → i)`).
- L'extraction du `preface` (titre long, type, date du document) est
  volontairement minimale : le type et la date fiables viennent de
  `meta.yaml`, pas d'une extraction de texte OCR par nature incertaine.
- Une coupure de mot en fin de ligne (`environ-\nnement`) est toujours
  recollée en supprimant le trait d'union. Si le trait faisait en fait
  partie du mot (`avant-\ngarde`), il disparaît aussi (`avantgarde`) :
  une erreur de français qu'un relecteur corrigera comme n'importe
  quelle autre coquille de transcription, pas un cas à gérer à part.
- Un scan peut contenir des pages sans rapport avec le texte légal
  (contenu relié par erreur avec le décret lors du scan). Rien ne les
  détecte automatiquement : le relecteur les reconnaît en comparant au
  scan et les omet simplement de `transcription.txt`, comme n'importe
  quel autre défaut du support papier. `meta.yaml.source.pages` reste
  le nombre de pages du PDF scanné tel quel, pas le nombre de pages
  effectivement transcrites.

## Tests

```
pip install -e ".[dev]"
pytest
```

`tests/fixtures/fixture-decret/` est un petit décret synthétique
(jamais un vrai texte de loi) utilisé pour tester le pipeline
complet — lexer, arbre, génération XML, validation contre le vrai
schéma OASIS Akoma Ntoso 3.0 vendu dans `schema/` — sans dépendre d'un
document réel. Le premier document réel travaillé sera ajouté dans
`documents/` (voir `documents/README.md`).
