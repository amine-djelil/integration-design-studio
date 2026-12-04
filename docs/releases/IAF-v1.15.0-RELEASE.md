# IAF Studio v1.15.0 — Campagne de validation architecturale

## Livré

- Six dossiers **fictifs**, chacun avec présentation PPTX, revendications sourcées, alternatives et contexte d'organisation ; 39 attentes manuscrites enregistrées avant la revue.
- `benchmark-architectures` : vérification des empreintes des sources, revue de citations, qualification des alternatives et application de six politiques fictives par périmètre.
- Contrôles d'attendus, absence d'approbation automatique, protection contre modifications et chemins non autorisés.
- Rapport de campagne + fiche de revue experte, kit **aveugle distinct** sans attentes ni notations de référence.
- Relecture locale d’un General Design EDI restreint **sans publication du document ni des conclusions détaillées**.
- Aucune dépendance vers une API/LLM externe et aucun code de flux déployable.

## Mesures et limites

- 39/39 concordances avec les **attendus du mainteneur** sur six cas.
- 12/12 contre-épreuves exploratoires : le changement de périmètre retire correctement la règle ; la modification d'une note déclarée change le jugement de l'alternative mais ne neutralise pas la règle organisationnelle.
- La preuve d'exactitude architecturale indépendante **n'existe pas encore** : zéro revue externe collectée.
- Les documents, contraintes et notes ont été construits pour le benchmark. Leur réalisme et leur couverture des vrais dossiers de conception ne sont pas établis.

## Campagne logicielle

**570/570 tests** sur la suite complète, **20** nouveaux tests, `tools/check.py` réussi. Le paquet Python `1.15.0` a été construit et installé indépendamment ; le replay du benchmark depuis le wheel a reproduit les **39/39** attentes du mainteneur. Voir `verification/v1.15/` pour les preuves. Les 12 contre-épreuves sont une vérification exploratoire distincte.

## Historique

Version basée sur IAF v1.14.0 (`8e555dd`). Code commité uniquement en local ; aucun dépôt GitHub distant modifié.
