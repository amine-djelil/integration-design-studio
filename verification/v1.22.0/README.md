# Vérification v1.22.0

- `unittest-811.log` : **811 cas exécutés, 811 réussis** (CPython 3.13). Même total sous CPython 3.10.20 (`unittest-811-py310.log`), dont 4 ignorés faute de `jsonschema` récent.
- `ci-replay.txt` : rejeu local des 23 étapes des cinq jobs CI, toutes réussies.
- `forms-e2e.json` : nouveau test jsdom contre un serveur local réel. Le script est fourni : `ui_forms_e2e.mjs`. Il vérifie que :
  - la démonstration se relit dans le formulaire, et ses éditeurs sont validés en direct ;
  - une saisie au formulaire est écrite dans le JSON ;
  - renommer un critère met à jour les appréciations et les liens ;
  - seuls les faits admissibles sont proposés comme preuves ;
  - un critère vide est signalé avec le chemin du champ ;
  - un dossier construit de zéro au formulaire seul demande le recalcul des empreintes, devient conforme, puis la revue s'exécute ;
  - les éditeurs restés liés aux anciennes alternatives sont signalés chacun sur son propre éditeur.
- `review-e2e.json`, `archive-e2e.json`, `upgrade-e2e-*.json` : non-régression de l'atelier, de l'archivage et du rejeu après mise à jour du moteur.
- `wheel-smoke.json` : la roue 1.22.0 embarque `ui/review-forms.js`, et la validation de la démonstration répond « VALID » depuis la roue installée.
