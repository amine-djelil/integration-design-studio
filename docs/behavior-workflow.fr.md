[English version](behavior-workflow.md)

# Décrire erreurs délais et garanties attendues

Version 0.5.0. Le guide produit un comportement candidat versionné avec ses
branches de défaillance. Les hypothèses restent indépendantes de la plateforme
et soumises au moteur commun de revue.

## Essayer en une commande

Python 3.10 ou supérieur, depuis la racine extraite, sans installation ni clé :

```bash
python -m iaf behavior-demo --output ../essai-comportements
```

Le dossier doit être nouveau. Lire RESULTATS.md, guided/project/DESIGN.md,
state-graph.json et traces/*.json. Onze scénarios illustrent nominal, rejet,
persistance, reprises bornées et issues de réconciliation. Cinq autres invariants
portent sur budget, révisions, rejeu, bundle et absence de décision automatique.

Les événements sont synthétiques et étiquetés par le scénario. Aucun appel ERP,
broker ou plateforme, validation de payload ou mesure de latence n’est exécuté.
Les mots persisted, matching_record et confirmed_no_effect ne sont pas des faits
que le programme aurait établis sur un système réel.

## Compléter le besoin guidé

La commande guide produit behavior-answers.json et behavior-questions.json en plus
du questionnaire métier. Laisser null ce qui reste inconnu. Le guide génère
behavior.json quand le design est proposé, puis le conserve dans les preuves.
pending_questions et pending_behavior_questions restent distingués ; leur somme
figure dans total_pending_questions.

```bash
python -m iaf guide --file examples/guided/intake.json --answers examples/guided/answers.json --behavior-answers examples/behavior/answers.json --classification synthetic --output ../mon-design
```

Ces réponses sont pédagogiques. Pour un vrai projet, remplir les fichiers issus
de son propre guide et conserver la classification appropriée. Ne pas modifier
intake_sha256 : il lie les réponses à l’objectif. Le guide calcule ensuite les
empreintes du besoin et des contrats. Le complément de comportement se remplit
dans le fichier ; il n’est pas encore intégré aux prompts du terminal.

| Déclaration | Sens |
|---|---|
| timeout_ms | Budget maximal proposé par tentative |
| max_attempts | Nombre total maximal de remises, première tentative incluse |
| retry_delay_ms | Délai fixe proposé entre tentatives, inutile pour une seule tentative |
| correlation_key et owner | Identité reliant demande, traitement et résultat, avec responsable |
| reconciliation_owner et strategy | Responsable et moyen de distinguer succès, conflit, absence d’effet confirmée et résultat inconnu |
| success_definition | Signal d’acceptation métier, distinct d’un reçu de transport |
| receipt_boundary | Reçu d’acceptation au producteur, pas commit d’offset consommateur |
| durability_mechanism | Persistance proposée pour le patron asynchrone |

Le moteur contrôle la présence et certaines cohérences. Une déclaration renseignée
ne devient pas une garantie : la revue humaine et les preuves restent nécessaires.
Les champs requis absents ne peuvent pas être acceptés comme simples questions.

## Acquittement et résultat métier

Les patrons sont limités : reçu après persistance pour durable-async, après succès
métier pour request-response. D’autres protocoles peuvent être valables mais
nécessitent un autre modèle. Après un reçu asynchrone, un rejet métier peut encore
survenir. Après une réponse synchrone perdue, la réconciliation peut établir le
succès du scénario sans que le client ait reçu sa réponse.

## Tentatives et délai

Le contrôle calcule le sous-budget déclaré :

```text
max_attempts × timeout_ms + (max_attempts − 1) × retry_delay_ms
```

Un sous-budget supérieur au délai de bout en bout bloque ce plan, qui ne suppose
pas de coupure globale interrompant les tentatives. Réviser les budgets ou décrire
un autre protocole. Un PASS reste arithmétique : validation, mapping, attente en
file, autres appels et réconciliation ne sont pas mesurés. Il ne prouve pas le SLA.

Une erreur temporaire ne signifie pas absence d’écriture. L’événement synthétique
temporary_failure_no_effect peut utiliser le budget de reprise ; response_lost et
temporary_failure_unknown_effect passent par RECONCILE. Aucun HTTP 4xx ou 5xx
n’est classé automatiquement. Le contrat du système doit préciser sa sémantique.

Un simple résultat « non trouvé » n’est pas accepté. confirmed_no_effect représente
une absence d’effet confirmée, à qualifier et prouver hors simulation. Un conflit
ou résultat inconcluant aboutit à HOLD.

## Tracer et réviser

```bash
python -m iaf behavior-trace --behavior ../essai-comportements/guided/behavior.json --events ../essai-comportements/traces/lost_response_unknown-input.json --output ../trace-rejouee.json
```

Une trace contient schema behavior-trace/0.1, behavior_sha256 et events. Une trace
d’une autre version, une séquence impossible, un événement après état terminal ou
plus de mille événements sont refusés. Une suite incomplète reste en attente.
declared_retry_wait_ms additionne les délais déclarés sans attendre ni mesurer.

Les commandes design et design-revise acceptent aussi --behavior. L’étape invoke
et l’empreinte du besoin doivent correspondre. Un changement produit une nouvelle
revue ; les anciennes sources restent intactes. Un changement de plateforme peut
conserver le comportement et le besoin, tout en exigeant une revue de réalisation.

## Limites et compatibilité

Le modèle porte sur une remise et ses phases environnantes. Pas encore de saga,
fan-out parallèle, compensation, backoff exponentiel, multi-écritures coordonnées,
notification complète ou commit d’offset consommateur. Aucune validation de payload
par XSD/JSON Schema ni preuve d’identité métier réelle n’est exécutée.

Les anciens briefs/profils/options restent utilisables sans comportement ; aucune
couverture opérationnelle supplémentaire n’est alors revendiquée. Le nouveau guide
l’attache par défaut. Documents et propositions passent à 0.3 ; les anciens documents
et Runs nécessitent leur ancien exécuteur pour un rejeu strict. Aucune migration silencieuse :
depuis la 1.19.2 (ADR-032), la lecture accepte un exécuteur plus récent qui recalcule le
résultat à l’identique et signale sinon `CHANGED_UNDER_CURRENT_ENGINE` ; le rejeu crée une
nouvelle révision explicite.
