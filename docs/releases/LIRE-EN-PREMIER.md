# IAF Studio v1.18 — Local, architecture uniquement

[English version](LIRE-EN-PREMIER.en.md) · [English documentation index](../README.md)


**Commencer** : `COMMENCER-ICI.md` et `docs/review-workbench.md`.

Le nouveau parcours **Atelier de revue avancée** regroupe les moteurs déjà présents (citation, alternative, organisation et HLD/DD). Il utilise des faits et décisions fournis, jamais une compréhension autonome du document ; les arbitrages demeurent humains. Aucune donnée restreinte n'est fournie dans la distribution.

# IAF Studio v1.7 — lancement rapide

Une évolution du moteur **de revue de conception** : citations PowerPoint,
contradictions déclaratives et preuves de contrôles. Aucun document utilisateur
restreint ne figure dans cette archive.

Essayer un cas synthétique :

```bash
python -m iaf evidence-review --source examples/evidence/synthetic-orders.pptx \
  --file examples/evidence/synthetic-assessment.json --output ../revue-evidence
```

Puis lire `../revue-evidence/REVIEW.md` et
`docs/architecture-evidence-review.md`.

Le Studio historique est toujours accessible avec `python -m iaf app --open`,
et la revue Git-native avec `python tools/git_review.py --output ../revues-git`.
La décision d'approbation appartient à un architecte habilité.
