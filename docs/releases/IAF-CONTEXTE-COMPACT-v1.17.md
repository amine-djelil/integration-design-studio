# IAF — Reprise compacte v1.17

**But** : concevoir, comparer, revoir et documenter des **architectures** d'intégration ; pas exécuter de flux SAP, Boomi, Workato, EDI ou agents. Architecture neutre, sources traçables, validation humaine finale ; politiques d'organisation séparées des standards génériques et contraintes de projet.

**État** : v1.16 = 600 tests, correspondance humaine politique→critère et revue sémantique bornée. v1.17 = nouveaux contrôles `technical_warrants.py` qui comparent des exigences projet et propriétés de design **déclarées**, sans politique d'organisation. Unité et périmètre exacts ; donnée absente = inconnue ; valeur contradictoire = question de revue, jamais non-conformité réelle calculée. Contrats et sources liés par SHA-256. Compatible avec les HLD/DD et `evaluate-decision --technical-warrants`.

**Validation v1.17** : 642/642 tests logiciels, 6 tensions artificielles sur 6 détectées, 6 témoins sur 6 sans faux signal. Benchmark synthétique **rédigé par le mainteneur**, pas de score de justesse architecturale. Paquet Python installable et benchmark depuis l'installation vérifiés. Les avis d'experts restent à collecter ; un format versionné permet d'enregistrer leurs désaccords sans authentifier leur identité.

**Commandes** : `python -m iaf benchmark-technical --corpus examples/technical_warrants/manifest.json --benchmark examples/architecture_benchmark/manifest.json --output /tmp/iaf-bench` ; détails : `docs/technical-warrants.md` et ADR-029.

**Suite recommandée** : organiser deux revues indépendantes de dossiers réalistes, qualifier les sources et critères de vérité avant les scores, étudier les faux positifs hors du jeu synthétique, renforcer l'extraction des contraintes/contrats depuis les General Designs ; garder LLM consultatif et décisions humaines.
