# IAF Studio v1.9 — Journal de vérification

Date : 2026-11-06.

## Exécuté localement

- `python tools/check.py` : contrôle de syntaxe, whitespace et schémas : PASS.
- `python -m unittest tests.test_context_rules tests.test_context_rule_corpus -q` : **40/40 PASS**.
- 18 modules `python -m unittest tests.<module> -q` en environnement de travail local : **377/377 PASS**. Les sorties individuelles figurent dans `logs/`, et le décompte complet dans `test-summary.json`.
- Un module historique `test_boundaries` importe `test_framework` par nom court : exécuter ce module avec `PYTHONPATH=tests:.` depuis la racine. Le premier échec d'import et la relance concluante sont tous deux conservés dans `logs/` ; il ne s'agissait pas d'un test fonctionnel en échec.
- `python -m iaf evaluate-decision ... --rulebook ... --context ...` : 12 couples option/règle, 6 applicables, 6 non applicables, 4 gaps de qualification. Décision humaine : NOT_RECORDED.
- `python -m iaf evaluate-rule-corpus ...` : 9 scénarios synthétiques, **54/54 attentes** ; aucun jugement d'expert réel fourni.
- `python -m pip wheel --no-deps --no-build-isolation .` puis installation isolée et exécution de `iaf --version` et `iaf evaluate-rule-corpus` : PASS.

## Limites de preuve

Ces essais vérifient le moteur et sa logique d'applicabilité. Le benchmark est fictif, ses attentes ne sont pas produites par deux architectes indépendants. La qualité d'une recommandation sur un dossier réel, l'authenticité d'une politique interne ou l'exactitude de l'interprétation métier ne sont pas démontrées par ces tests.

Aucun document client n'est inclus dans la distribution. Aucune exécution d'un flux sur une plateforme cible n'est recherchée.
