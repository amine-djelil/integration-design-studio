# IAF — Campagne de validation architecturale (banc d’essai synthétique)

**À lire avant les chiffres :** les attendus ont été rédigés par le mainteneur avant le lancement. Ce sont des assertions de non-régression et non une expertise indépendante.

- Cas : **6** ; assertions : **39/39** ; état logiciel : **MATCH**.
- Validité architecturale indépendante : **NON ÉVALUÉE** ; avis experts : **AUCUN**.
- Organisation : politiques **fictives**, métadonnées d’approbation non authentifiées.
- Aucun LLM externe, aucune donnée client, aucune architecture approuvée automatiquement.

| Dossier synthétique | Assertions | Conflits obligatoires* | Écarts org.* | Citations divergentes |
|---|---:|---:|---:|---:|
| API SAP : réponse, identité et création de commande | 7/7 | 1 | 1 | 1 |
| Diffusion d événements : pub/sub contre chaînage | 7/7 | 1 | 1 | 0 |
| Migration ESB vers iPaaS : frontières des règles | 6/6 | 2 | 1 | 0 |
| Transcodification : ownership et source de vérité | 6/6 | 1 | 1 | 0 |
| Agent IA : outil de lecture contre écriture ERP | 6/6 | 2 | 1 | 0 |
| EDI B2B : MFT puis API, acquittements et secrets | 7/7 | 1 | 1 | 0 |

* Sur la base des **déclarations d’entrée et règles fictives**, non d’un jugement sémantique autonome.

## Écarts au banc d’essai

Aucun écart aux assertions du mainteneur sur ce corpus.

## Questions ouvertes à qualifier avant toute approbation

### API SAP : réponse, identité et création de commande
- Quel acquittement vaut acceptation métier ?
- Quelle clé métier sert à l’idempotence SAP ?

### Diffusion d événements : pub/sub contre chaînage
- Quel ordre par Business Object est garanti ?
- Comment rejouer et surveiller chaque consumer ?

### Migration ESB vers iPaaS : frontières des règles
- Quel owner autorise une règle de validation métier ?
- Quelle preuve de régression des mappings ?

### Transcodification : ownership et source de vérité
- Quel owner fonctionnel approuve la transco ?
- Quelle politique de convergence SoT vers copie locale ?

### Agent IA : outil de lecture contre écriture ERP
- Quelles opérations peuvent modifier un BO ?
- Quelle approbation métier avant effet irréversible ?

### EDI B2B : MFT puis API, acquittements et secrets
- L’ACK confirme-t-il la réception ou la création SAP ?
- Le traitement des fichiers est-il hors ou dans le périmètre de la plateforme d’intégration ?

## Ce que le banc d’essai ne prouve PAS

- Un contenu absent ne peut pas être inféré du seul PowerPoint : l’extraction des faits est structurée par un humain.
- Une option notée favorable reste une **appréciation déclarée** ; IAF ne confirme pas sa vérité technique.
- Les règles organisationnelles sont fictives : le moteur ne vérifie ni leur adoption réelle ni l’autorité des approbateurs.
- Le banc d’essai ne démontre ni un classement fiable des options ni une exactitude architecturale mesurée.

## Protocole de revue indépendante à réaliser

1. Deux architectes distincts reçoivent uniquement les dossiers source, besoins, alternatives et règles fictives ; **pas** les assertions attendues ni les résultats IAF.
2. Chaque architecte évalue séparation métier/technique, résilience, contrats, sécurité et règles organisationnelles, avec justification sourcée.
3. Enregistrer les jugements et désaccords *avant* de révéler le rapport IAF ; arbitrer en présence des owners.
4. Mesurer rappels, faux positifs, omissions et cas indéterminés par famille ; ne publier un score qu’après cette étape.
