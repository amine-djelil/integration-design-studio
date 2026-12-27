# Contrats entre modules

[English version](contracts.md) · [Index de la documentation (anglais)](README.md)


Extension 0.5.0 : integration-behavior/0.1, behavior-answers/0.1 et
behavior-trace/0.1 sont des supports distincts. La proposition et le document de
design passent à 0.3 avec le comportement nullable, figé dans les sources du dossier.
Les objets canoniques restent en 1.0. Voir ADR-011 pour compatibilité et portée.

Extension 0.3.0 : design-options/0.1, design-justifications/0.1 et
review-resolutions/0.1 ; design-document et design-proposal passent à 0.2.
Les contrôles détaillés intègrent maintenant AnalysisResult, ValidationReport,
ArbitrationRequest et Run existants. Les anciennes enveloppes canoniques 1.0 restent
inchangées. Voir unified-design-review.md pour le contrat de compatibilité.

Depuis la version 0.2.0, le parcours expérimental de design ajoute les contrats de
support design-brief/0.1, design-profile/0.1 et source-evidence/0.1. Ils ne modifient
pas les cinq objets canoniques ou les enveloppes 1.0 ci-dessous. Le détail est
conservé comme SourceSnapshot structuré. Voir design-workflow.md et ADR-007.

## Convention des artefacts

Les cinq objets canoniques sont IntegrationRequirement, IntegrationFlow,
ArchitectureContext, AnalysisResult et ArchitectureDecision. Les autres types
sont des supports de communication ou de conservation, pas des objets métier
supplémentaires. Chaque type a son schéma `iaf/schemas/<Type>.schema.json`.

`iaf/schemas/` est généré, jamais édité à la main : c’est exactement la sortie de
`python -m iaf schemas --output iaf/schemas` (49 schémas : les types canoniques plus les
contrats de conception, de revue, de gouvernance, de connaissance et de corpus, en JSON canonique).
`tools/check.py` (exécuté en CI) et `tests/test_published_schemas.py` échouent si un schéma est
généré sans être publié, publié sans être généré, ou diffère octet pour octet.

Enveloppe : schema_version (exactement 1.0), kind, id, revision (entier positif),
created_at (horodatage d’enregistrement), links, content. Les références portent
kind, id, revision, sha256 de l’objet complet sous forme JSON canonique UTF-8.
Une révision est une photographie de l’objet, pas une version par champ.
Les identifiants sont limités à 96 caractères ASCII sûrs. Aucun chemin libre.

## Liaisons

| Opération | Entrée | Sortie | Refus |
|---|---|---|---|
| Import catalogues | catalog/1.0 et textes UTF-8 | SourceSnapshot et RuleSet | source absente, owner incohérent, conflit de règle, chemin sortant |
| Constituer dossier | références exactes besoin/flux/contexte/sources | IntegrationDossier | type erroné, référence absente ou empreinte invalide |
| Analyser | IntegrationDossier, RuleSet[], Provider facultatif | AnalysisResult | contribution hors contrat ou citation étrangère |
| Valider | AnalysisResult | ValidationReport | schéma/version/lien invalide, contrôle recalculé différent |
| Piloter | dossier, règles, Provider facultatif | Run et ArbitrationRequest[] | dépendance critique ou contrat invalide |
| Arbitrer | Run vérifié, compte OS autorisé, justification | ArchitectureDecision | mode incompatible, exception interdite, autorité absente |
| Rejouer | Run et fermeture de dépendances | comparaison déterministe | empreinte d’exécuteur différente, résultats altérés |
| Exporter/importer | racines et fermeture autonome | bundle/1.0 | checksum, conflit de révision, lien absent, contenu supplémentaire inaccessible |
| Analyser l’impact | décisions, dépendances, têtes actuelles | liste de signaux | intégrité des artefacts invalide |

Dossier, résultat et demande d’arbitrage restent trois contrats physiques distincts.
Une analyse peut produire zéro demande d’arbitrage : l’absence de demande n’est
pas l’absence d’un contrat obligatoire. Le contrôle des schémas précède leur utilisation.

## Résultats et modes

PASS : prédicat déterministe satisfait sur les déclarations. FAIL : prédicat non
satisfait. NOT_APPLICABLE : condition d’applicabilité explicitement fausse.
NOT_EVALUATED : contexte manquant, opération humaine attendue ou assistance absente.
ADVISORY : proposition d’assistant reçue ; elle ne remplace aucun contrôle.

Blocked : au moins un échec obligatoire non dérogeable, ou erreur de contrat/intégrité.
Partial : obligation non évaluée, avis obligatoire à arbitrer, ou échec dérogeable.
Continue : aucune obligation non résolue. Une assistance facultative absente
n’empêche pas Continue. Continue n’est jamais une décision d’architecture. Une décision peut résoudre explicitement
les arbitrages de méthode human d’un bilan Partial, sans modifier ce bilan ni créer
une dérogation. Les échecs déterministes ne peuvent pas être résolus par cette voie.

Les erreurs de contrat échouent sans publier de Run exploitable. Les échecs
fonctionnels produisent un Run Blocked ou Partial, afin de conserver les constats.
Les contrôles et erreurs d’écriture ne sont pas laissés au choix d’un assistant.

## Règles

Extension 0.4 : rule-bundle/1.1 ajoute la condition contains pour appartenance à
une liste. rule-bundle/1.0 conserve le contrat d’égalité précédent. intake/0.1,
guided-answers/0.1, governed-catalog/0.1 et governed-snapshot/0.1 sont des contrats
de support séparés ; voir ADR-010. L’enveloppe canonique reste 1.0, le contenu
RuleSet accepte explicitement les deux versions de rule-bundle.

Les catalogues comportent des règles déclaratives fermées. Conditions `applies` :
conjonction d’égalités sur chemins JSON. Une valeur absente donne UNKNOWN ; une
condition fausse suffit à rendre la règle non applicable. Prédicats : present,
nonempty, equals, in, min_count (listes et objets uniquement : une chaîne donne NOT_EVALUATED). Aucun eval, SQL, import Python ou script externe.

`mandatory` contrôle le passage ; `severity` contrôle la présentation. Une règle
facultative en échec ne devient pas une obligation implicite. `waivable` autorise
une exception explicite d’architecte, pas une réparation automatique du bilan.
Les identifiants de règles doivent être non ambigus à l’échelle du dossier ; aucune
priorité silencieuse générique/technologique/organisationnelle.

## Compatibilité et rejeu

Cette version accepte uniquement schema_version 1.0. Une autre version est refusée,
pas convertie implicitement. Des modifications de contenu créent des révisions.
Une évolution de schéma incompatible nécessite une migration explicite future.
Les champs inconnus sont refusés. Le validateur embarqué supporte uniquement les
mots-clés utilisés par les schémas publiés ; il n’est pas un validateur JSON Schema général.

Le rejeu compare les contenus fonctionnels et l’empreinte des sources Python et des
schémas, sans produire de nouveaux horodatages ou décisions. Les snapshots doivent
être présents et intègres. Les sorties IA archivées sont relues, pas régénérées.
Une source citée peut être fausse ; le système établit sa provenance déclarée, pas sa vérité.

## Import et assurance

Le bundle contient les sources sélectionnées en clair. L’export CLI exige une option
explicite pour des snapshots internal/restricted. Aucun export n’est un partage public.
Les décisions importées conservent l’identifiant d’instance d’origine. Elles ne sont
pas réputées approuvées par les rôles du nouveau poste. Une ratification crée une
nouvelle décision reliée à l’ancienne. Une empreinte n’est pas une signature.

## Catalogue de patterns (support, v1.3)

`pattern-library/0.1` et `pattern-definition/0.1` sont validés par `iaf.patterns`.
Ils lient chaque règle à ses sources et séparent référence documentaire et modèle borné.
`pattern-lab-report/0.1` et `pattern-lab-composition/0.1` documentent les résultats
synthétiques du laboratoire ; ils ne remplacent aucun contrat canonique ni arbitrage humain.
Les politiques dérivées restent draft et opt-in. Voir [le catalogue](pattern-catalog.fr.md).

## Composition EIP (support, v1.4)

`pattern-composition/0.1` décrit une chaîne linéaire synthétique.
`composition-design-check/0.1` atteste le contrôle structurel ;
`composition-witness-result/0.1` consigne les traces et empreintes d’un exemple.
Ces résultats ne sont pas des arbitrages et ne sont pas encore rattachés au dossier canonique.
Voir [le périmètre précis](pattern-composition.fr.md).

## Inventaire des interfaces (support, ADR-038)

`interface-inventory/0.1` liste les interfaces lues dans les tableaux d’un deck PowerPoint, avec ce que l’utilisateur
a confirmé (tableaux, lignes d’en-tête, rôle des colonnes, système de référence, champs obligatoires, nombre annoncé),
les constats et les contrôles non évalués. Il est lié au SHA-256 de la source. Ses constats sont des observations à
confirmer : ils ne créent aucun fait, ne changent aucun verdict et ne sont pas rattachés à un dossier.
Voir [ADR-038](decisions/ADR-038.fr.md).

## Préanalyse (support, ADR-039)

`preanalysis-confirmation/0.1` contient ce que l'utilisateur confirme pour un deck : la lecture des tableaux (la
confirmation de `interface-inventory/0.1`), l'ID de demande, les citations du besoin fonctionnel et les points ouverts.
`read` répète ce qu'IAF a affiché ; il ne sert jamais de source quand le document est rédigé. Un fichier `TO_CONFIRM` ne
donne aucun document. `preanalysis-settings/0.1` donne la sévérité de chaque type de remarque. Le document (Markdown, HTML)
est un brouillon, pas un contrat. Voir [ADR-039](decisions/ADR-039.fr.md).

## Règles sur les interfaces (support, ADR-040)

`interface-rules/0.1` contient les règles déclaratives d'une organisation, appliquées par la préanalyse aux interfaces d'un deck.
Ce n'est pas le pack de politiques d'organisation, qui évalue une décision de conception. Voir
[comment en écrire un](interface-rules.fr.md) et [ADR-040](decisions/ADR-040.fr.md).

## Composition pilote (v1.5)

L’extension facultative `composition` de `pilot-input/1.0` lie design, witness et
expected_output à l’entrée figée. Le moteur recalcule la comparaison à l’oracle ;
un écart est un constat obligatoire non dérogeable. La classification synthetic
est exigée. Les contrats canoniques restent inchangés. Voir studio-composition.md.

## Revue Git-native (support v1.6)

`iaf-git-review/0.1` est un manifeste pour orchestrer le parcours CI ; il ne
modifie pas les cinq objets canoniques. Il contient une identité de dossier,
une classification `synthetic`, les chemins relatifs vers le besoin, le profil,
les contrats archivés et les patterns sourcés, avec entrées de design facultatives.
Les contrats référencés sont rapprochés par SHA-256 canonique des empreintes du
besoin. Le résultat `iaf-git-review-result/0.1`, puis le rapport agrégé
`iaf-git-review-summary/0.1`, portent `BLOCKED` ou `REVIEW_REQUIRED`.
`REVIEW_REQUIRED` ne doit jamais devenir `APPROVED` par simple passage CI.
Le brouillon ADR n'est pas une `ArchitectureDecision`. Voir `git-native-ci.md`.
