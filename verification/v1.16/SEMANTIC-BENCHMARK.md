# IAF — Contre-épreuves d’appréciations (synthétiques)

**Cette campagne ne mesure pas la justesse des architectures.** Elle injecte des erreurs de notation connues du mainteneur et vérifie qu’une violation obligatoire déclarée ne disparaît pas sous une note favorable.

- Mutations contrôlées détectées : **6/6**
- Critères non concernés épargnés : **6/6**
- Validation experte indépendante : **aucune**.

| Cas fictif | Critère altéré | Détection | Pas de faux conflit sur témoin |
|---|---|---|---|
| sap-synchronous-order | identity | OUI | OUI |
| event-fanout | distribution | OUI | OUI |
| esb-to-ipaas | business-owner | OUI | OUI |
| transco-governance | master | OUI | OUI |
| agentic-erp-write | permission | OUI | OUI |
| edi-cross-boundary | secrets | OUI | OUI |

Les mappings règle → critère et les données de conception restent des déclarations qui exigent une vérification par l’architecte.

