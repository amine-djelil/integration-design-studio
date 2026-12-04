# IAF Studio v1.18.0 — Atelier de revue unifié

[English version](IAF-v1.18.0-RELEASE.en.md) · [English documentation index](../README.md)


7 novembre 2026 — Livraison locale indépendante des plateformes d'intégration.

## Ce qui est utilisable

- Depuis `python -m iaf app --open` : ouvrir **Atelier de revue avancée** (`/review`).
- Importer un PowerPoint `.pptx` (8 MiB maximum), indexer le texte des diapositives et calculer son empreinte.
- Créer des faits/citations et contrôles sourcés à l'aide du formulaire guidé, ou importer les objets JSON versionnés.
- Relier en option une décision avec exigences, critères, alternatives, règles organisationnelles et détails HLD/DD.
- Exécuter la revue documentaire et les moteurs de décision existants, consulter risques, organisation, HLD, Detailed Design, couverture et ADR en brouillon.
- Conserver les dossiers sous une racine locale et exporter les rapports ; le PowerPoint original est exclu du ZIP sauf consentement explicite. Réimport possible avec le ZIP **avec sources**.
- Réaliser tout le parcours sur un dossier synthétique fourni via **Explorer un cas fictif**.

## Vérifications réalisées

- Suite complète : **659 tests sur 659** (`python -m unittest discover -s tests -p 'test_*.py' -q`), contre 642 avant la tranche.
- Jeux de preuves synthétiques SHA-vérifiés réépinglés à l'identifiant du moteur 1.18 ; contrôles `WARRANT_STALE` préservés, aucun test assoupli.
- Nouveau module : **17 tests**, dont API HTTP locale, sessions, ZIP, source altérée, classification, références et réimport.
- Paquet `integration-architecture-framework==1.18.0` construit, installé dans un environnement indépendant, réexécuté depuis `/tmp` : **5 risques, 8 points ouverts, `REVISION_REQUIRED`** sur la démonstration EDI fictive.
- HTML et JavaScript statiques inspectés ; composants du formulaire pilotés en navigateur simulé. Navigation navigateur complète non attestée dans l'environnement de test.

## Limites et sécurité

La v1.18 réutilise les moteurs déterministes. Elle **ne comprend pas automatiquement** un General Design ni ne génère spontanément une architecture à partir de sa prose. Pour une revue complète, les exigences, faits et alternatives doivent être qualifiés et leurs versions reliées ; les politiques internes sont fournies séparément, jamais inventées ou réputées approuvées. Aucun LLM externe n'est appelé par ce parcours.

L'outil est prévu pour un **poste de confiance**, sur loopback, avec jeton de session et permissions de l'OS. Ce n'est pas une application multi-utilisateur avec SSO, chiffrement applicatif ou gouvernance des accès d'entreprise. Les exports de rapports peuvent contenir des informations classifiées même sans le PowerPoint ; suivre les règles internes de partage. Aucun dossier client n'est distribué.

Documentation d'usage : `COMMENCER-ICI.md`, `docs/review-workbench.md`, ADR-030, `docs/STATE-COMPACT.md`.

## Prochaine étape

Pilote ergonomique sur des dossiers autorisés, réduction de la saisie manuelle des alternatives et collecte d'appréciations d'architectes indépendants. **Les tests ne remplacent pas l'arbitrage humain.**
