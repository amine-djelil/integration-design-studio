[Version française](measure-preanalysis.fr.md)

# Measure the pre-analysis on your own decks

The aim: know how many of your remarks the tool finds, how many it misses, and what it reports for nothing. You do the measure yourself. The folder stays **outside any Git repository**, and the script prints counts only.

1. **Write your remarks first,** before you look at what the tool finds. Copy [`remarks-template.csv`](../evaluation/preanalysis-measure/remarks-template.csv) to `<deck>.remarks.csv`, one line per remark and per interface.
2. **Run the pre-analysis** of the decks into the same folder. It writes `<deck>.inventory.json`.
3. **Measure:** `python tools/measure_preanalysis.py ~/measure/june`
4. **Decide.** Uncertain matches are in `decisions.csv`, in your folder. Answer `yes` or `no` in the last column, then run step 3 again.

| Column | Content |
|---|---|
| `interface` | the identifier as in the deck; empty when the remark is about the whole list |
| `field` | `identifier`, `source`, `target`, `object`, `direction`, `pattern`, `transport`, `volume`, or empty |
| `type` | `EMPTY_FIELD`, `VALUE_TO_SPECIFY`, `DIRECTION_MISMATCH`, `DUPLICATE_IDENTIFIER`, `DIVERGENT_VALUES`, `STRUCK_ROW`, `PARTLY_STRUCK_ROW`, `COUNT_MISMATCH`, or `OTHER` |
| `on_table` | `yes` if the tables are enough to make the remark, `no` if it needs the text, a diagram or your knowledge |
| `minutes` | the time to find it and write it |

Commas or semicolons, English or French column names: a file saved by Excel works.

## Read the result

- **`found`:** same interface, field and type, or a match you accepted. **`missed`:** a remark on a table that no finding matches.
- **`outside_tables`:** remarks the tool cannot make. They are not counted as missed; compare their minutes with the total before you conclude.
- **`false_alerts`:** findings that match none of your remarks. If one is right and you had not seen it, write `right` in `decisions.csv`: it moves to `right_but_not_noted`. Without an answer it counts against the tool.
- **`minutes`:** the time of your own remarks. `found` is the most the tool could save; the time to confirm the tables and read the draft is yours to note, and to subtract.
- The rules of your organization are not measured: the inventory holds the general checks only.

Fictional example, with figures computed by hand: `python tools/measure_preanalysis.py evaluation/preanalysis-measure/example --synthetic`. It writes `decisions.csv` in that folder; delete it afterwards.
