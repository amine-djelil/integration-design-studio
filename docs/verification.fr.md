[English version](verification.md)

# Vérification de la version 1.0.0

La livraison Studio ajoute les tests du sous-ensemble de contrats et mappings,
du service de projet, de l’API HTTP, du blocage des décisions, des sauvegardes et
des enregistrements interrompus. Voir [studio-release.md](studio-release.fr.md).
Les journaux de livraison sont fournis dans verification/ de l’archive.
Les sections ci-dessous conservent les explications des vérifications du noyau.

# Vérification des versions

## Version 0.5.0

206 tests réussis localement sur Python 3.12/Linux, dont 36 tests de comportement.
Les cinq démonstrations demo, design-demo, review-demo, guide-demo et behavior-demo
ont été exécutées. Cette dernière vérifie seize invariants et produit onze traces
de scénarios synthétiques, sans appel ERP, validation de payload ou mesure de temps.
La syntaxe, les fixtures et les schémas ont été contrôlés. Le wheel a été construit
et installé hors réseau, puis les démonstrations guide-demo et behavior-demo
exécutées depuis le paquet installé, en dehors du dossier source.

Les preuves sont dans evidence/behavior-v0.5. Elles couvrent aussi le rejeu et le
transfert des nouveaux supports, la conservation du besoin et du comportement lors
d’un changement de cible, le blocage d’un budget incohérent, la distinction reçu
technique/résultat métier, les réponses perdues et les reprises bornées. Aucune
approbation réelle ni exécution de plateforme ou LLM n’est attestée. La CI distante
et les systèmes Windows/macOS ne sont pas qualifiés dans cette session.

## Version 0.3.0

142 tests réussis localement sur Python 3.12/Linux. Vérification de syntaxe,
espaces, schémas et fixtures : réussie. Démonstrations demo, design-demo et
review-demo exécutées ; leurs résumés et la sortie de tests sont dans
evidence/review-v0.3. Le dernier exercice vérifie douze invariants du parcours
unifié, dont le refus d’approuver un dossier incomplet, l’impossibilité de
contourner ses contrôles par un jeu de règles minimal, la conservation des
documents historiques et le réexamen après changement d’option.

Les tests couvrent aussi les formulaires vides, périmés ou modifiés, la cohérence
du contexte canonique avec le profil figé, les sélecteurs de contexte manquants,
les références de mécanismes, les critères de comparaison incomplets et le
parcours CLI révision → formulaire → décision de démonstration → statut.

Toutes les décisions exécutées dans ces exercices portent l’assurance
demonstration. Aucune approbation métier réelle, aucune exécution de plateforme
et aucun appel LLM. La CI est mise à jour mais non exécutée sur GitHub dans cette
session. Les plateformes Windows et macOS ne sont pas qualifiées ici.

Les preuves historiques ci-dessous décrivent leur version d’origine, pas le
nombre actuel de tests. Voir remaining-work.md pour les capacités non réalisées.

## Version 0.1.0

Date de réalisation : 31 octobre 2026. Les preuves détaillées sont dans `evidence/`.
Cette version est complète pour le périmètre local conception/revue spécifié ici ;
elle ne prétend pas terminer la vision de production de l’article.

## Critères du dossier de reprise

| Exigence | Réalisation | Preuve |
|---|---|---|
| Cinq objets canoniques | Schémas distincts et révisions | ContractTests et StoreTests |
| Trois échanges entre couches | Dossier, résultat, arbitrage | tests des types et des frontières |
| Contrat/version/lien obligatoire | Refus avant consommation | unknown_content, schema_version, hidden_reference, missing_reference |
| Historique immuable | Nouvelle révision et ancien contenu conservé | new_revision_preserves_old_bytes |
| Pas d’héritage d’approbation | Comparaison des révisions exactes | new_flow_revision_is_not_covered |
| Règles contextualisées | Conditions et inconnues explicites | nonpublic, unknown_applicability, financial_profile |
| Sources et règles fédérées | Deux propriétaires distincts, snapshots | successful_federation et source_update |
| Conflit sans arbitrage implicite | Refus des identifiants contradictoires | conflicting_independent_rules |
| Analyse significative | Source, authentification déclarée, idempotence, retry et décimales | complete_without_ai et cas négatifs |
| IA facultative | NoAI et import consultatif | ProviderTests et mandatory_assisted_rule |
| Contrôles non contournables | Recalcul des résultats, refus d’avis illégitime | validation_recomputes, provider_cannot_override |
| Arbitrage humain ordinaire | Résolutions distinctes des dérogations | human_arbitration_can_be_resolved_without_exception |
| Exceptions limitées | Règles dérogeables explicitement listées | nonwaivable, exceptions_incomplete |
| Autorité et justification | Compte local, rôle, rationale | unauthorized_actor, rationale_required, revoked_local_role |
| Impact indirect | Graphe Run → analyses/règles/sources | indirect_source_impact, new_rule_revision |
| Rejeu déterministe | Snapshots et empreinte d’exécuteur | replay_pinned_inputs, engine_change |
| Transfert du dossier | Bundle autoportant et import atomique | BundleTests et démonstration installée |
| Rapports | Vue des faits, résultats, arbitrages et décisions | report_exposes_limits |
| Ligne de commande | Parcours réel en sous-processus, chemins avec espaces | CliTests |
| Projet distribuable | Wheel construit et installé hors dossier source | installed-package.json et install.txt |

## Résultats observés

85 tests passent localement sur Python 3.12/Linux. Vérification de syntaxe et de
cohérence des fixtures et schémas : réussie. Sept scénarios de démonstration passent :
Continue nominal ; Blocked sans authentification ; Continue après correction ;
Partial avec contexte inconnu ; Partial avant résolution de la question humaine ;
Continue avec un avis d’assistant simulé ; Continue dans un second contexte de
plateforme déclaré. Une décision de démonstration résout la question humaine sans
modifier le bilan historique ni la traiter comme une dérogation.

L’exécution du paquet installé reproduit ces modes et possède la même empreinte
fonctionnelle que la source. Les bundles sont réimportés et tous les Runs rejoués.
L’évolution d’une source signale une décision par dépendance indirecte sans la modifier.

## Portée des preuves

Aucun de ces tests n’est une observation d’un job Workato, d’une route Camel ou d’un
appel de modèle distant. Les contextes de plateformes et les contributions d’assistant
sont synthétiques. La portabilité démontrée porte sur le dossier et ses contrats,
pas sur le déploiement natif de flux. Les décisions livrées sont marquées demonstration.
Les tests d’autorité locale ne qualifient pas une fédération d’identité d’entreprise.
Le workflow GitHub est fourni ; son exécution distante et les protections de branche
ne sont pas attestées. Windows et macOS ne sont pas testés dans cette session.

## Évolutions nécessaires avant usage d’entreprise

Brancher une identité et des droits vérifiables, qualifier les profils de plateformes
sur comptes réels, approuver les règles par leurs propriétaires, définir rétention et
confidentialité des snapshots, et établir un protocole de migration des schémas.
Ces sujets sont explicitement hors du périmètre qualifié de cette version locale.
