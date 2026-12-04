# Vérification v1.23.0

- `unittest-823.log` : **823 cas exécutés, 823 réussis** (CPython 3.13). Même total sous CPython 3.10.20 (`unittest-823-py310.log`), dont 4 ignorés faute de `jsonschema` récent.
- `ci-replay.txt` : rejeu local des 23 étapes CI, toutes réussies.
- `dossier-e2e.json` : nouveau test jsdom, contre un serveur local réel ; le script est fourni (`ui_dossier_e2e.mjs`). Parcours :
  1. création d'un dossier de conception, listé « Conception » ;
  2. « Soumettre à revue » : revue préremplie avec 3 critères et 2 alternatives, et bandeau de provenance ;
  3. liens entre critères et contrôles au formulaire, empreintes recalculées, dossier conforme, revue exécutée ;
  4. provenance « repris tel quel » affichée sur la revue ;
  5. « Repartir en conception » : émetteur et destinataire repris, dossier enregistré avec sa provenance vérifiée ;
  6. liste finale de 3 dossiers, chacun avec son type et son origine.
- `archive-e2e.json` : archivage et restauration dans les deux écrans, avec les scripts compagnons chargés comme dans la page servie (`ui_archive_e2e_v123.mjs`).
- `forms-e2e.json`, `review-e2e.json`, `upgrade-e2e-*.json` : non-régression du formulaire 1.22, de l'atelier et du rejeu après mise à jour du moteur.
- `wheel-smoke.json` : la roue 1.23.0 embarque `home.js` et `review-forms.js` ; l'index et la passerelle répondent depuis la roue installée.
