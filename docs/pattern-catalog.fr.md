[English version](pattern-catalog.md)

# Catalogue sourcé — Studio 1.3.0

Le catalogue sépare trois choses : concept publié, adaptation IAF à discuter,
et comportement réellement testé. Il complète la conception locale existante.
Le sélecteur Studio conserve ses deux patrons requête–réponse et remise
asynchrone durable. Une fiche ne génère pas encore un nouveau design Studio.

## Utilisation

Dans Studio, ouvrir **Catalogue sourcé**, filtrer par famille, puis consulter
les références et les règles proposées. Fermer le catalogue restitue le formulaire.
Les liens externes ne sont ouverts que sur action de l’utilisateur.

```bash
python -m iaf patterns
python -m iaf patterns --id eip.aggregator
python -m iaf patterns --export ../mes-patterns
python tools/check_patterns.py --output ../mon-laboratoire-patterns
```

Utiliser un répertoire de sortie neuf. L’export contient `patterns.json`, les
24 fiches individuelles (20 références et, depuis l’ADR-035, 4 patterns `studio.*` sélectionnables dans le Studio) et `catalog.json`, importable par le mécanisme de
connaissances existant. Il n’active aucun ruleset. La classification par défaut
est internal ; choisir `--classification public` seulement si les notes sont publiques.
`draft-policy-catalog.json` et `draft-policies.json` sont une voie distincte,
explicitement optionnelle : 34 règles draft, revue locale requise. Leur import
ne constitue pas une approbation et les contrôles existants restent applicables.

## Couverture livrée

| Famille | Fiches | Modèles bornés | Design Studio supplémentaire |
|---|---:|---:|---:|
| EIP | 10 | 4 | 0 |
| Microservices | 4 | 0 | 0 |
| Workflows IA | 5 | 0 | 0 |
| Agent autonome | 1 | 0 | 0 |

Le routeur impose un choix unique ou une destination par défaut explicite.
L’enrichisseur refuse les références ambiguës, absentes ou l’écrasement implicite.
Le découpeur crée index, total et corrélation pour 1 à 1000 éléments.
L’agrégateur traite un groupe, attend tous les indices, ignore les doublons exacts,
refuse les conflits et utilise une échéance logique explicite. L’état est en mémoire.
Ces choix précis sont des adaptations IAF, pas des prescriptions universelles EIP.

Le laboratoire vérifie 23 comportements, dont les six ordres d’arrivée de trois
fragments, une composition de quatre modèles avec oracle explicite et sept
rejets de provenance incorrecte. Le rapport lie le catalogue et le fichier des
modèles à leurs empreintes. Le scénario composé est codé en Python ; aucune
interprétation générique de blueprint, persistance ou distribution n’est prouvée.

## Références et droits

Chaque fiche contient auteur, titre, URL, section précise, version ou mention
non versionnée, date de consultation, interprétation et limites. Les pages non
versionnées peuvent évoluer : leur date de consultation ne fige pas leurs octets.
La vérification structurelle hors ligne ne vérifie pas la disponibilité future
ni l’authenticité du contenu distant. Voir la [bibliographie](pattern-sources.fr.md).

Les formulations et règles IAF sont propres au projet. Les illustrations, textes
intégraux et exemples de code des éditeurs ne sont pas reproduits. Le catalogue
ne présume pas une licence open source sur les publications citées. Une citation
n’autorise pas à redistribuer des éléments protégés sous la licence du dépôt.

## Suite recommandée

1. Faire revoir sources et adaptations par un architecte identifié.
2. Choisir un besoin réel avant d’ajouter des modèles ; saga et outbox nécessitent
   notamment des transactions, compensation et reprises que ce laboratoire ne prouve pas.
3. Définir les contrats de composition avant un éditeur graphique ou un runtime.
4. Qualifier chaque adaptateur sur sa plateforme ; conserver les décisions et
   les limites de traduction dans le dossier exporté.
5. Pour l’IA, qualifier autorisations, budgets, critères d’arrêt et validation
   humaine avec de vrais essais séparés. Aucun appel LLM n’a lieu ici.

L’apport démontré de cette version est la traçabilité locale et testable des
fiches, règles et preuves. Elle ne démontre ni originalité des patterns ni
supériorité sur ISA-M ou CALM.

Voir [la recette de cette livraison](pattern-verification.fr.md).
