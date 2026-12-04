[English version](unified-design-review.md)

# Concevoir réviser et décider dans un même projet

Version 0.3.0. L’entrée reste indépendante des plateformes et organisations.
Cette version ferme la rupture entre proposition détaillée et revue : tout dossier
de design est évalué par le moteur commun, même lors d’un run avec d’autres règles.
Les décisions restent explicites et attachées à des versions exactes.

## Essayer le parcours en une commande

Python 3.10 ou supérieur. Depuis la racine du projet, sans installation ni clé :

```bash
python -m iaf review-demo --output ../essai-revue
```

Le répertoire doit être nouveau. RESULTATS.md et summary.json décrivent douze
invariants. La démonstration produit un brouillon incomplet, refuse de l’approuver,
ajoute options et mécanismes, exerce une seule décision simulée, change le candidat
et vérifie que la décision antérieure doit être réexaminée. Elle reproduit aussi
l’ancien cas de contournement avec une règle ne vérifiant que le nom du flux.
Ce cas reste désormais Blocked. Aucun compte, LLM ou tenant n’est contacté.

La décision simulée est marquée demonstration. Elle n’a pas valeur d’approbation
réelle et ne devient pas une approbation locale applicable. Le helper de simulation
refuse un workspace local réel. La commande design et les révisions ne créent
jamais d’ArchitectureDecision.

## Préparer une conception et ses justifications

```bash
python -m iaf design --need examples/design/need.json --profile examples/design/workato.json --options examples/design/options.json --justifications examples/design/justifications.json --classification synthetic --output ../mon-projet
```

Les options et justifications fournies sont pédagogiques. Remplacer leur contenu
par celui du projet ; ne pas présenter les hypothèses ERP de l’exemple comme des
garanties attestées. Le brief_sha256 de ces deux fichiers doit être recalculé si
le besoin change. Il correspond au JSON canonique UTF-8, clés triées, sans espaces.
Les valeurs de noms de plateformes servent à sélectionner le contexte déclaré,
pas à détecter automatiquement une capacité fournisseur.

Sorties : design.json, DESIGN.md, dossier-bundle.json et workspace. Le JSON de
commande retourne aussi le run_token réel à utiliser pour la revue. DESIGN.md
contient les alternatives, mécanismes, contrôles et arbitrages du moteur commun.
Le ValidationReport du Run est le bilan de référence. La propriété mode interne
de la proposition ne couvre que sa première vérification structurelle ; elle ne
remplace pas le bilan de revue complet.

Un résultat Partial retourne le code 2 ; Blocked retourne 3. Ces codes ne signifient
pas que les fichiers n’ont pas été écrits. L’absence de justification structurée
ou d’options laisse des obligations non résolues. Une exigence sans couverture,
une capacité explicitement unsupported ou l’absence de candidat dans un registre
d’options fourni bloque. La présence d’un mécanisme ne prouve pas sa validité :
une revue humaine de satisfaction est nécessaire pour chaque exigence.

## Réviser sans écraser le dossier précédent

```bash
python -m iaf design-revise --file ../mon-projet/design.json --profile examples/design/boomi.json
```

La commande retourne le chemin réel du nouveau document, par exemple
design-r2.json, son rapport, son bundle et un nouveau Run. Les entrées omises sont
conservées ; une modification du besoin impose de mettre à jour les enregistrements
liés à son empreinte. Le projet conserve son identité et sa classification. Ne pas
introduire des données réelles dans un projet classé synthetic : créer alors un
projet correctement classé. Une révision identique est refusée comme inutile ; une
base qui n’est plus la dernière révision est refusée comme dépassée.

L’ancien design.json reste intact et rejouable avec le même exécuteur. Il n’est pas
renommé automatiquement en dernière version. Pour la révision suivante, utiliser
le chemin renvoyé par la commande précédente. Les décisions restent attachées à
leur ancien Run ; impact signale les changements de dépendances sans les réécrire.

```bash
python -m iaf design-verify --file ../mon-projet/design-r2.json
python -m iaf design-status --file ../mon-projet/design-r2.json
python -m iaf --workspace ../mon-projet/workspace impact
```

## Conduire la revue humaine

Lire le design et ses preuves. Utiliser le token exact du Run retourné, représenté
ici par TOKEN_REEL. La génération d’un formulaire vide n’approuve rien :

```text
python -m iaf --workspace ../mon-projet/workspace review-form --run TOKEN_REEL --output ../revue.json
```

L’architecte remplit lui-même chaque rationale après examen de la question et des
sources. Une réponse doit exposer le jugement et ses conditions, pas un simple
« OK ». Le formulaire est lié au Run exact ; un formulaire d’une autre révision,
une question modifiée, un doublon ou une justification vide sont refusés.
Les contrôles déterministes non résolus ne sont pas transformés en questions
humaines et ne peuvent pas être levés par ce formulaire.

Après sa revue, l’architecte autorisé peut exécuter lui-même :

```text
python -m iaf --workspace ../mon-projet/workspace decision --id decision-001 --run TOKEN_REEL --outcome approve --rationale JUSTIFICATION_GLOBALE --resolutions-file ../revue.json
```

Ces commandes sont un mode d’emploi, pas des commandes exécutées pour un vrai
dossier dans cette livraison. Un rejet ou un report n’exige pas d’accepter les
arbitrages. Ne pas fournir de fichier de résolutions pour ces outcomes. Le niveau
d’identité est toujours local_os ; ni SSO, ni signature d’entreprise.

Les rapports générés sont des vues figées. design-status calcule l’état courant ;
la commande report peut produire un nouveau rapport de revue incluant les décisions
enregistrées. Aucun fichier historique n’est modifié par une décision.

## Limites et compatibilité

Les cinq objets canoniques et les schémas d’enveloppe 1.0 sont conservés. Les détails
du design sont des supports structurés SourceSnapshot, pas des objets canoniques
supplémentaires. Le document et la proposition passent à 0.2 ; options,
justifications et formulaire de résolutions sont des contrats 0.1.

Les documents 0.1 produits par l’outil 0.2.0 doivent être vérifiés avec cet ancien
exécuteur. Aucune conversion silencieuse n’est fournie. Leurs briefs et profils
0.1 peuvent alimenter une nouvelle conception 0.3.0. Les anciens Runs exigent aussi
leur ancien exécuteur. Les changements d’interprétation des scopes sont documentés
dans ADR-009 ; les fixtures synthétiques ont été migrées explicitement.

L’outil reçoit encore une topologie structurée. Il ne propose pas automatiquement
les bonnes architectures à partir d’une phrase libre. Les comparaisons d’options
restent renseignées par l’architecte, les profils technologiques illustratifs,
les règles d’organisation textuelles à revoir et les preuves runtime NOT_RUN.
Une approbation de design accepte une conception et ses hypothèses ; elle ne vaut
ni recette importable, ni preuve d’équivalence, ni autorisation de déploiement.
