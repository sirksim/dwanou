# documents/

Chaque sous-dossier ici est un document réel travaillé par le
pipeline : `source.pdf`, puis `transcription.txt` et `meta.yaml`
(produits par `parsepdf`), puis `eids.lock` et `output.xml` une fois
`build` lancé. Seul `exemple-decret/` fait exception — voir plus bas.

## Nom du dossier

`documents/AAAA-MM-JJ-<type>-<slug>/` — littéralement les champs
`date`, `type` et `slug` de `meta.yaml`, dans cet ordre, collés par
des tirets. Rien de plus à décider une fois ces trois champs remplis :

- `AAAA-MM-JJ` est la date de publication au Journal Officiel (celle
  qui apparaît dans l'en-tête du Moniteur, pas la date de scan ni de
  transcription) — ça garde les documents triés chronologiquement et
  ça évite toute collision entre deux textes du même nom.
- `<type>` est le type du document (`decret`, `loi`, `arrete`, ...).
- `<slug>` est un court fragment du titre, choisi à la main plutôt que
  dérivé mécaniquement du titre complet. Les titres de décrets/lois
  haïtiens sont longs et formulaïques ("DÉCRET INSTAURANT... POUR
  TROIS (3) MOIS") ; les réduire en slug donnerait quelque chose
  d'illisible sans rien ajouter d'utile. Choisissez plutôt 1 à 3 mots
  qui identifient le document pour un humain (`etat-urgence`, pas la
  phrase entière).

`type`, `date` et `slug` restent des champs distincts dans
`meta.yaml` (ils forment aussi, séparément, l'URI FRBR
`/akn/ht/<type>/<date>/<slug>`) — le nom de dossier ne fait que les
recoller pour qu'un humain qui parcourt `documents/` puisse trier et
reconnaître un texte sans ouvrir `meta.yaml`.

Aucun de ces trois champs ne se devine depuis le nom du fichier
scanné : les dates qui apparaissent dans un nom de fichier PDF (export
d'un scanner, app mobile, etc.) ne sont pas fiables — elles peuvent
désigner tout autre chose que la date de publication de ce document-là
(par exemple la date d'un décret *antérieur* que celui-ci abroge ou
révise). Le dossier reste sans date/type tant que `parsepdf` puis une
lecture réelle du scan ne les ont pas confirmés.

## Exemple de référence

`exemple-decret/` n'est pas un document réel : c'est un décret
entièrement inventé (pas de scan, texte écrit directement) dont le
`meta.yaml` est intégralement complété — sans aucun `TODO` — et dont
`output.xml`/`eids.lock` sont déjà commités, tels que produits par
`build`. C'est la référence à consulter en premier pour voir à quoi
ressemble un `meta.yaml` fini et un dossier mené jusqu'au bout du
pipeline ; voir `exemple-decret/README.md` pour le détail. C'est aussi
pour ça que son nom ne suit pas la convention
`AAAA-MM-JJ-<type>-<slug>/` ci-dessus : n'ayant jamais été publié, il
n'a pas de vraie date de gazette à encoder.

## Document de référence

`2026-06-02-decret-etat-urgence/` est le premier document réel du dépôt : un
décret instaurant l'état d'urgence, publié au Moniteur du 2 juin 2026,
scanné puis transcrit. Une fois `meta.yaml` complété et `build` passé
dessus avec succès, il sert de référence : un nouveau contributeur
peut lancer le pipeline dessus et comparer le résultat au XML déjà
commité, pour confirmer que son environnement fonctionne avant de
toucher à un vrai document. C'est aussi ce document qui sera relu en
CI à chaque push.

En attendant, `tests/fixtures/fixture-decret/` joue ce rôle pour la
suite de tests automatisée : un petit décret entièrement inventé,
utilisé uniquement pour exercer le pipeline de bout en bout.
