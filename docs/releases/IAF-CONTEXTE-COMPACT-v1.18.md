# IAF — Reprise compacte v1.18 (2026-11-07)

[English version](IAF-CONTEXTE-COMPACT-v1.18.en.md) · [English documentation index](../README.md)


**Finalité** : assistant d'architecture d'intégration, non moteur de flux. Architecture indépendante des éditeurs, règles générales distinctes des politiques de chaque organisation, preuves explicites et décision humaine.

**Version** : v1.18 après v1.17 (642 tests précédemment rapportés). Nouveau `/review` dans le serveur local : importe PowerPoint et JSON de faits, alternatives, règles et HLD/DD ; appelle `architecture_assessment` et `decision_evaluation` sans réécrire les moteurs ; persiste et exporte localement. Un formulaire permet d'ajouter manuellement des faits et des contrôles sourcés. Cas EDI fictif intégré. **Aucune extraction sémantique automatique de faits ou proposition LLM dans Studio.**

**Lancer** : `python -m iaf app --open` → Atelier de revue avancée → cas fictif → Exécuter la revue. Guide : `docs/review-workbench.md` ; ADR-030.

**Sécurité** : loopback + jeton de session ; classifications, sources et empreintes contrôlées ; PPTX exclu par défaut de l'export ; démonstration réseau limitée aux PPTX fictifs embarqués. Ne pas publier de données client ni présenter les politiques déclarées comme approuvées.

**Suite** : mesurer l'usage ergonomique sur des dossiers réels autorisés, vérifier la qualité des choix avec relecteurs indépendants, simplifier l'édition des alternatives et la qualification des preuves. Aucun test d'exécution de flux cible n'est demandé.
