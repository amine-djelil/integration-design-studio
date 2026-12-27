[English version](measure-preanalysis.md)

# Mesurer la préanalyse sur vos propres decks

Le but : savoir combien de vos remarques l'outil retrouve, combien il en manque, et ce qu'il signale pour rien. Vous faites la mesure vous-même. Le dossier reste **hors de tout dépôt Git**, et le script n'affiche que des comptes.

1. **Écrivez d'abord vos remarques,** avant de regarder ce que l'outil trouve. Copiez [`remarks-template.csv`](../evaluation/preanalysis-measure/remarks-template.csv) sous le nom `<deck>.remarks.csv`, une ligne par remarque et par interface.
2. **Lancez la préanalyse** des decks dans le même dossier. Elle écrit `<deck>.inventory.json`.
3. **Mesurez :** `python tools/measure_preanalysis.py ~/mesure/juin`
4. **Décidez.** Les rapprochements incertains sont dans `decisions.csv`, dans votre dossier. Répondez `oui` ou `non` dans la dernière colonne, puis relancez l'étape 3.

| Colonne | Contenu |
|---|---|
| `interface` | l'identifiant écrit dans le deck ; vide si la remarque porte sur toute la liste |
| `champ` | `identifiant`, `source`, `cible`, `objet`, `sens`, `pattern`, `transport`, `volume`, ou vide |
| `type` | `EMPTY_FIELD` (champ vide), `VALUE_TO_SPECIFY` (valeur à préciser), `DIRECTION_MISMATCH` (sens incohérent), `DUPLICATE_IDENTIFIER` (identifiant répété), `DIVERGENT_VALUES` (valeurs différentes), `STRUCK_ROW` (ligne barrée), `PARTLY_STRUCK_ROW` (barrée en partie), `COUNT_MISMATCH` (nombre annoncé différent), ou `AUTRE` |
| `sur_tableau` | `oui` si les tableaux suffisent pour faire la remarque, `non` s'il faut le texte, un schéma ou vos connaissances |
| `minutes` | le temps pour la trouver et l'écrire |

Virgules ou points-virgules, noms de colonnes en français ou en anglais : un fichier enregistré par Excel convient.

## Lire le résultat

- **`found` (retrouvées) :** même interface, même champ et même type, ou un rapprochement que vous avez accepté. **`missed` (manquées) :** une remarque sur un tableau qu'aucun constat ne rejoint.
- **`outside_tables` (hors tableaux) :** les remarques que l'outil ne peut pas faire. Elles ne comptent pas comme manquées ; comparez leurs minutes au total avant de conclure.
- **`false_alerts` (fausses alertes) :** les constats qui ne rejoignent aucune de vos remarques. Si l'un d'eux est juste et que vous ne l'aviez pas vu, écrivez `juste` dans `decisions.csv` : il passe dans `right_but_not_noted`. Sans réponse, il compte contre l'outil.
- **`minutes` :** le temps de vos propres remarques. `found` est le maximum que l'outil peut épargner ; le temps de confirmer les tableaux et de relire le brouillon est à noter par vous, et à déduire.
- Les règles de votre organisation ne sont pas mesurées : l'inventaire ne contient que les contrôles généraux.

Exemple fictif, avec des chiffres calculés à la main : `python tools/measure_preanalysis.py evaluation/preanalysis-measure/example --synthetic`. Il écrit `decisions.csv` dans ce dossier ; supprimez-le ensuite.
