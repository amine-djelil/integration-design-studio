# IAF — Reprise compacte, 1.33.1 (2026-12-27)

[English version](STATE-COMPACT.md) · [Index de la documentation (anglais)](README.md)

**Finalité** : assistant d'architecture d'intégration, non moteur de flux. Architecture indépendante des éditeurs, règles générales distinctes des politiques de chaque organisation, preuves explicites et décision humaine.

**Version** : 1.33.1, voir [l'historique](../CHANGELOG.md). Nouveau depuis la 1.32.7, première préversion publique : sept contrôles de migration, l'inventaire des interfaces (ADR-038), la préanalyse (ADR-039, proposé, expérimental), les règles d'une organisation sur l'inventaire (ADR-040, proposé, expérimental) et la mesure sur de vrais decks.

**Deux entrées** : `python -m iaf app --open` pour le Studio (concevoir un flux) et [l'atelier de revue](review-workbench.fr.md) (relire un document) ; `python -m iaf --help` pour la ligne de commande. L'interface démarre en anglais, le français est en option.

**À partir d'un PowerPoint** : lire les tableaux, confirmer, contrôler, rédiger la préanalyse. Sans LLM. L'assistant LLM facultatif est séparé, et chacune de ses propositions demande une relecture ([connaissances et assistance LLM](knowledge-and-assist.fr.md)).

**Sécurité** : loopback et jeton de session ; aucun appel sortant par défaut ; classifications, sources et empreintes contrôlées ; PPTX exclu par défaut de l'export. Aucun vrai dossier dans le dépôt, même anonymisé.

**Suite** : ratifier l'ADR-039 et l'ADR-040, puis [mesurer la préanalyse](measure-preanalysis.fr.md) sur de vrais decks, hors du dépôt. Une revue par un expert indépendant reste à faire.
