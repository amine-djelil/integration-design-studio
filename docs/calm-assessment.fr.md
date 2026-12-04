[English version](calm-assessment.md)

# Étude de réutilisation CALM et résultats des cas — version 1.1

## Conclusion de conception

Réutiliser CALM comme vue d’échange est faisable sur les trois cas couverts. Cette
livraison produit une projection validable par les schémas officiels 1.2 et garde
le dossier IAF comme source de la revue. Elle ne démontre pas encore qu’un socle
entièrement CALM serait plus ou moins coûteux, ni qu’IAF est unique ou supérieur.
Aucune migration du noyau n’est justifiée par les seules validations de schéma.

L’apport à éprouver est la collecte et la revue propres à l’intégration, avec
contrôles explicites des inconnues et des effets incertains. Les schémas versionnés,
patterns, métadonnées, contrôles et outils Git/CI existent déjà dans CALM.

## Échange réalisé

| Élément IAF | Projection CALM 1.2 | Limite |
|---|---|---|
| Participant logique | node system | Ni ressource déployée ni capacité qualifiée |
| Étape | relationship connects | Une transformation interne est une auto-relation logique |
| Dépendances à ordre unique | flow et transitions | Ordre partiel conservé en métadonnées, aucun ordre total inventé |
| Exigences et responsabilités | metadata.iaf | Pas de contrôle CALM exécutable automatiquement |
| Contrats | Identifiant, version, empreinte en métadonnées | Schémas payload complets dans le bundle IAF |
| Options / mécanismes / inconnues | Métadonnées | Un consommateur peut les ignorer |
| Comportement | Métadonnées | Aucun simulateur CALM ou artefact d’exécution généré |
| Observations de migration | Métadonnées | Déclarations conservées, équivalence non établie |
| Décisions / histoire | Bundle IAF séparé | Aucune autorité transférée vers CALM |

Le rapport calm-projection.json accompagne chaque fichier. L’export n’est pas
un aller-retour et ne remplace pas une ArchitectureDecision. Aucun protocole HTTP,
AMQP ou autre n’est inventé si l’entrée ne le déclare pas.

## Vérification et réutilisation

Les schémas FINOS 1.2 sont conservés sans modification sous third_party/calm-1.2,
avec LICENSE, NOTICE et PROVENANCE.json : dépôt architecture-as-code, commit
3678be543fc3855d0ad5086709b13694e77e5d18. Les empreintes Git blob sont vérifiées
avant validation. La version actuelle du dépôt redirige les travaux de schéma
vers finos/calm-schema ; épingler une release évite de dépendre du déplacement des
fichiers de main. Aucun schéma draft n’est utilisé implicitement.

L’outil facultatif tools/validate_calm.py utilise python-jsonschema 4.25.1 et des
références locales. Il valide le JSON contre les schémas CALM officiels ; il ne
constitue pas une exécution de la CLI officielle ni une qualification de CALM Studio
ou Hub. La vérification des identifiants et liens de notre projection est distincte.
Une validation de schéma ne prouve ni une architecture correcte ni un comportement métier.

## Trois cas : ce qui est vérifié

Les entrées, traces attendues et défauts injectés sont versionnés sous evaluation/cases.
Les journaux exécutés sont livrés dans verification/evaluation/.

- Synchrone : création de réservation, transformation, budget déclaré et réponse perdue.
- Asynchrone : état de stock, persistance avant reçu et résultat différé.
- Migration : observations fictives conservées, rapprochement inconclusif en HOLD,
  correspondance et conflit distingués, reprise uniquement sous hypothèse d’absence d’effet confirmée.

Chaque dossier reste Partial avant jugement humain. Les défauts empêchent l’approbation.
Aucune décision positive réelle n’est créée ; les tentatives négatives utilisent
exclusivement des dossiers synthétiques. Les traces reçoivent des événements étiquetés,
sans appel ERP, broker ou délai réel. L’ordre des révisions de stock, les doublons
réels et l’équivalence source/cible restent à qualifier.

## Défaut découvert

Le cas synchrone avec transformation a échoué sur la v1 : les justifications de
SLO citaient transform, qui ne déclarait pas cette couverture. La v1.1 corrige la
génération et vérifie la création de ce dossier. Ce résultat montre une lacune de
la couverture des démonstrations antérieures ; les 227 tests ne suffisaient pas à
établir que tous les usages déclarés étaient opérationnels.

## Limites encore constatées

- Les arbitrages humains sont nombreux : l’effort de revue peut annuler le gain de collecte.
- Le document source Studio est un texte conservé, pas une extraction sémantique.
  L’exemple de migration détaillé utilise séparément l’API de design avec observations normalisées.
- La projection CALM préserve beaucoup de détails en métadonnées : l’interopérabilité
  sémantique reste faible tant qu’un autre outil ne les exploite pas.
- Aucune observation de gain de temps, qualité perçue, adoption, coût de maintenance
  ou comparaison en séance avec ISA-M / CALM.

La décision pratique est de tester le protocole humain avant d’élargir les patterns.
Le module de projection et les fixtures sont réutilisables si l’orientation devient
une extension de CALM. Les métriques humaines sont volontairement NOT_RUN et les
bénéfices marché NOT_PROVEN dans les résultats.

## Reproduire

```bash
python tools/evaluate_cases.py --output ../evaluation-iaf
python -m pip install '.[validation]'
python tools/validate_calm.py ../evaluation-iaf/01-sync/architecture.calm.json ../evaluation-iaf/02-async/architecture.calm.json ../evaluation-iaf/03-migration/architecture.calm.json ../evaluation-iaf/03-migration/migration.calm.json
```

Le premier appel est déterministe pour les résultats fonctionnels, pas pour les
identifiants, dates et durées techniques. Les valeurs métier des trois cas ne sont
pas des règles universelles. Le protocole humain est dans evaluation-protocol.md.

Sources : https://calm.finos.org/core-concepts/flows/ ; https://calm.finos.org/core-concepts/patterns/ ;
https://github.com/finos/architecture-as-code/commit/0fc4649a3d68bc6418150b66f67430843c858fd1 ;
schémas exacts et licences dans third_party/calm-1.2/PROVENANCE.json.
