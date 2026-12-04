# IAF Studio v1.17.0 — Contrôles techniques hors politiques organisationnelles

## Changements

- `iaf/technical_warrants.py` : rapprochement typé exigences projet / propriétés de l'alternative (valeurs déclarées, même périmètre et unité), sans pack organisationnel ni LLM.
- CLI `evaluate-decision --technical-warrants` : résultat JSON, `TECHNICAL-WARRANTS.md`, report enrichi et reprise des questions dans les HLD/DD lorsque générés.
- `benchmark-technical` : six dossiers fictifs (SAP, événementiel, migration ESB, transcodification, agent IA, EDI), une notation volontairement favorable contradictoire et un témoin par dossier. Les données sont épinglées par SHA-256.
- Modèle `architecture-technical-expert-labels/0.1` : dépôt explicite d'avis externes, couverture, consensus auto-déclarés, désaccords, inconnus ; aucune approbation ou identité prétendument authentifiée. Sans avis fournis, aucun score expert n'est calculé.
- Exports JSON Schema, tests et job GitHub Actions à corpus synthétique, documentation et ADR-029.

## Vérifications exécutées

- 642 tests de non-régression réussis, dont 42 nouveaux (logs inclus dans l'archive).
- 6/6 tensions artificielles détectées et 6/6 témoins épargnés.
- Paquet Python v1.17.0 construit, installé sans le code source puis rejoué depuis ses fixtures empaquetées ; CLI revue et benchmark : succès.
- YAML de CI parsé, contrôles de source, schémas et copies de fixtures : succès.
- Aucun document client / confidentiel, aucune API fournisseur, aucun dépôt distant modifié.

## Limites

Les seuils et faits techniques du corpus sont **fictifs et encodés par le mainteneur**. Les citations prouvent une présence, pas une vérité. Le benchmark ne mesure pas la justesse d'une recommandation architecturale réelle. Aucun avis d'architecte indépendant n'a encore été reçu ou authentifié. Le contrôle ne déduit pas automatiquement des seuils depuis les documents, ne crée pas de flux exécutables, n'approuve pas les ADR.

## Mode d'emploi

Voir `README.md`, `docs/technical-warrants.md`, `IAF-CONTEXTE-COMPACT-v1.17.md` et le rapport `verification/v1.17/TECHNICAL-BENCHMARK.md`. Code et historique Git sont archivés ensemble pour faciliter la reprise.
