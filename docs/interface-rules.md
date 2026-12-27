[Version française](interface-rules.fr.md)

# Write the rules of your organization

A rules file adds your own checks to the [pre-analysis](review-workbench.md). It is a JSON file (`interface-rules/0.1`). Nothing in it is executed.

1. Copy [`examples/interface_rules/synthetic-rules.json`](../examples/interface_rules/synthetic-rules.json) **outside any Git repository**.
2. Set `classification` to `internal` or `restricted`. IAF then refuses the file if it lies in a repository.
3. Replace the rules. Each one needs an `id`, a `text` (the sentence shown in the document), a `source`, an `owner`, a `severity` and a `kind`.
4. Run it, or give the file in the panel:

```sh
python -m iaf preanalysis --classification internal --output ~/drafts/june --source a.pptx --accept "a.pptx=ERP" --rules ~/rules/our-rules.json
```

| `kind` | Fields | The rule is broken when |
|---|---|---|
| `required_field` | `patterns`, `field` | the interface has one of the patterns and gives no value for the field |
| `forbidden` | `systems` (two), `field` (`pattern` or `transport`), `values` | the interface links the two systems, in either direction, with one of the values |
| `expected_pattern` | `direction` (`outbound` or `inbound`), `patterns` | the interface leaves (or enters) the reference system with another pattern |
| `volume_limit` | `patterns`, `above`, `units` | the interface has one of the patterns and its volume is above the number |
| `allowed_values` | `field`, `values` | the value is not in the list |
| `identifier_format` | `formats` | the identifier fits no mask: `#` is a digit, `@` a letter, the rest is written as is |

Severities: `blocker`, `condition`, `architecture`, `pending`, `settled`, `documentary`, `disagreement`.

## What to know

- **Write every spelling.** `Event` and `Événement` are two values. Case and spacing do not matter. The document lists the patterns of the deck that no rule names, and the rules that concern no interface: look there first for a misspelling.
- **Not evaluated is not respected.** A missing value, two values in conflict, or a value close to a forbidden one ("Event / File" for `File`) gives "Rule not evaluated", under "Pending", with the reason.
- **Give the unit of a volume.** `units` holds the words accepted in the cell or in the header of the column, such as `day`, `jour`, `daily`. "12k", "> 500" or a volume without a unit is not evaluated.
- A rule sees one interface at a time.
