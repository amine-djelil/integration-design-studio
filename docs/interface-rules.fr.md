[English version](interface-rules.md)

# Écrire les règles de votre organisation

Un fichier de règles ajoute vos propres contrôles à la [préanalyse](review-workbench.fr.md). C'est un fichier JSON (`interface-rules/0.1`). Rien n'y est exécuté.

1. Copiez [`examples/interface_rules/synthetic-rules.json`](../examples/interface_rules/synthetic-rules.json) **hors de tout dépôt Git**.
2. Mettez `classification` à `internal` ou `restricted`. IAF refuse alors le fichier s'il se trouve dans un dépôt.
3. Remplacez les règles. Chacune demande un `id`, un `text` (la phrase affichée dans le document), une `source`, un `owner` (propriétaire), une `severity` et un `kind` (type).
4. Lancez la commande, ou donnez le fichier dans le panneau :

```sh
python -m iaf --lang fr preanalysis --classification internal --output ~/brouillons/juin --source a.pptx --accept "a.pptx=ERP" --rules ~/regles/nos-regles.json
```

| `kind` | Champs | La règle est enfreinte quand |
|---|---|---|
| `required_field` | `patterns`, `field` | l'interface a l'un des patterns et ne donne aucune valeur pour le champ |
| `forbidden` | `systems` (deux), `field` (`pattern` ou `transport`), `values` | l'interface relie les deux systèmes, dans un sens ou dans l'autre, avec l'une des valeurs |
| `expected_pattern` | `direction` (`outbound` ou `inbound`), `patterns` | l'interface sort du système de référence (ou y entre) avec un autre pattern |
| `volume_limit` | `patterns`, `above`, `units` | l'interface a l'un des patterns et son volume dépasse le nombre |
| `allowed_values` | `field`, `values` | la valeur n'est pas dans la liste |
| `identifier_format` | `formats` | l'identifiant ne suit aucun masque : `#` est un chiffre, `@` une lettre, le reste s'écrit tel quel |

Sévérités : `blocker`, `condition`, `architecture`, `pending`, `settled`, `documentary`, `disagreement`.

## À savoir

- **Écrivez chaque graphie.** `Event` et `Événement` sont deux valeurs. La casse et les espaces ne comptent pas. Le document liste les patterns du deck qu'aucune règle ne cite, et les règles qui ne concernent aucune interface : cherchez-y d'abord une faute de frappe.
- **Non évaluée ne veut pas dire respectée.** Une valeur absente, deux valeurs en conflit ou une valeur proche d'une valeur interdite (« Event / File » pour `File`) donne « Règle non évaluée », dans « En attente », avec la raison.
- **Donnez l'unité d'un volume.** `units` contient les mots acceptés dans la cellule ou dans l'en-tête de la colonne, comme `day`, `jour`, `quotidien`. « 12k », « > 500 » ou un volume sans unité n'est pas évalué.
- Une règle voit une interface à la fois.
