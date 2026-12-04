# IAF 1.7.0 — revue de conception appuyée par le General Design (6 novembre 2026)

Cette livraison complète IAF 1.6, sans écraser ses mécanismes de conception,
ses objets canoniques, ses décisions ni la chaîne de revue Git.

**Fonctionnalité nouvelle :** indexation textuelle locale d'un PPTX,
vérification de citations par diapositive, contrôle des empreintes, rapprochement
de faits déclarés avec périmètre explicite, contrôle des preuves documentaires
pour les questions d'architecture et références bibliographiques qualifiées.
Les rapports enregistrent les points à arbitrer ; une citation vérifiée n'est
pas une validation automatique du raisonnement associé.

**Vérifications :** 313 tests par modules tous passés, dont 21 nouveaux ;
construction du wheel 1.7 et revue du cas synthétique. Une revue restreinte
était conduite localement à partir d'un document de travail utilisateur ;
aucun contenu ni rapport de cette source n'est fourni dans l'archive.
Consulter `verification/v1.7/VERIFICATION.md`.

**Démarrage :** `python -m iaf evidence-review --file examples/evidence/synthetic-assessment.json --source examples/evidence/synthetic-orders.pptx --output ../resultats-v1.7`.
Guide : `docs/architecture-evidence-review.md`. La compatibilité avec le
Studio et la revue Git historique est conservée.

---

# IAF 1.6.0 — revue d’architecture sur Git (2 novembre 2026)

Cette édition conserve le Studio 1.5 et ajoute une chaîne autonome de revue CI. Elle
réutilise le moteur existant : aucun changement des décisions déjà prises ni des
formats historiques des dossiers du Studio. L’archive v1.5.0 et son historique
restent disponibles séparément.

**Livré :** manifests JSON versionnés, contrats scellés par empreinte canonique,
rejeu déterministe, catalogue sourcé, rapport global et par cas, brouillon ADR
non approuvé, quatre exemples synthétiques (EIP, commande ERP, saga et agent IA),
job GitHub Actions lecture seule qui publie le résumé et attache les preuves.
La CI bloque sur un dossier rejeté et ne transforme jamais une revue en décision.

**Vérifié localement :** 291 tests Python réussis (14 modules de tests), contrôle
des schémas et références réussi, quatre revues en REVIEW_REQUIRED et zéro
rejet de dossier. Les essais ont été réalisés sous Linux ; aucune CI GitHub
hébergée n’a été lancée ni aucun dépôt externe modifié. L’approbation humaine
et une règle de branche obligatoire doivent être configurées par les responsables
du dépôt cible. Ce sont des conditions de gouvernance **non réalisées ici**.

Consulter [docs/git-native-ci.md](../git-native-ci.md) et lancer :

```bash
python tools/git_review.py --output ../resultats-iaf
```

---

# IAF 0.4.0 — livraison du 1 novembre 2026

Cette version complète une première tranche du parcours besoin → design cible.
Elle ne termine pas toutes les capacités envisagées pour un outil de production.

## Livré

- Objectif en langage courant puis questionnaire terminal, sans saisie de topologie ni calcul manuel d’empreintes.
- Deux pistes limitées : requête-réponse et asynchrone durable. Le choix de la piste est explicite.
- Production des étapes candidates, exigences, options et mécanismes proposés, puis revue commune.
- Conservation des réponses, du contrat fourni, des unités et des inconnues dans le dossier et ses preuves.
- Catalogues du kit de gouvernance chargés indépendamment du profil technologique. Les anciens champs organization_rules restent compatibles ; ils ne sont pas supprimés silencieusement.
- Brouillons/retraits bloquants, dates contrôlées, conflits déclarés, révisions conservant leurs politiques par défaut.
- Correction de l’applicabilité financière : un tag supplémentaire n’exclut plus le contrôle. Nouveau contrat explicite rule-bundle/1.1.

## Vérifications exécutées

170 tests passent ; contrôles de sources et schémas passent. Les démonstrations de base, de transférabilité (11 invariants), de revue (12) et de parcours guidé (12) passent. Installation hors réseau dans un répertoire isolé puis démonstration du paquet installé réussies. Résultats détaillés dans evidence/release-v0.4 et evidence/guided-v0.4.

Le code a été essayé ici sous Linux uniquement. La matrice CI Windows/Linux est fournie mais n’a pas été exécutée à distance. Les anciens résultats contenus dans evidence/demo et evidence/design-v0.2, review-v0.3 sont historiques et ne prouvent pas le nouvel exécuteur.

## Limites et suite

Les patrons ne couvrent pas toutes les architectures. Pas encore de lecture générale de General Design Word ni de modèle exhaustif de branches, compensations et frontières transactionnelles. Les références d’approbation des politiques restent déclaratives : leur publication autorisée et les identités d’entreprise ne sont pas authentifiées. Les contradictions non déclarées ne sont pas détectées par un solveur. Les sources des brouillons hérités du kit n’ont pas été revalidées dans cette livraison.

Aucun catalogue réel n’a été approuvé, aucun job de plateforme, appel LLM ou déploiement n’a été exécuté. Les profils cibles restent illustratifs. Les inconnues exigent une revue ; les mécanismes proposés ne constituent pas une preuve de leur exécution.

Lire DEMARRER.txt puis docs/guided-workflow.md. Conserver l’exécuteur 0.3 pour rejouer ses anciens Runs ; 0.4 ne réécrit pas ces preuves.
