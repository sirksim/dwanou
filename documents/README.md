# documents/

Chaque sous-dossier ici est un document réel travaillé par le
pipeline : `documents/<slug>/source.pdf`, puis `transcription.txt`,
`meta.yaml`, `eids.lock` et `output.xml` une fois construit.

Le premier document réel (`2026-06-02-etat-urgence/` dans la
spécification d'origine) sera ajouté ici dès que son scan source est
disponible, committé en entier (PDF, transcription, eIds, XML) pour
servir de référence : un nouveau contributeur pourra lancer le
pipeline dessus et comparer le résultat au XML déjà commité, pour
confirmer que son environnement fonctionne avant de toucher à un vrai
document. C'est aussi ce document qui sera relu en CI à chaque push.

En attendant, `tests/fixtures/fixture-decret/` joue ce rôle pour la
suite de tests automatisée : un petit décret entièrement inventé,
utilisé uniquement pour exercer le pipeline de bout en bout.
