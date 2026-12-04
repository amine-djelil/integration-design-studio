# Vérification v1.18 — rejeu indépendant

Rejeu de la suite de tests et des étapes CI de la version 1.18.0 par l'audit technique indépendant
(`reviews/IAF-v1.18/01-technical-audit/IAF_TEST_EXECUTION_REPORT.md`), sur deux interpréteurs
(CPython 3.13 Linux et CPython 3.10 dans une machine virtuelle macOS), sans accès réseau pendant les tests.

- `unittest-659.log` : exécution complète en mode verbeux — **659 cas exécutés, 659 réussis**.
- `environment.json` : interpréteurs, nombre de cas, étapes CI rejouées, roue construite et installée isolément.

Ce que ces journaux ne prouvent pas : la justesse d'une architecture examinée avec l'outil, la couverture de
Windows et de Python 3.12 (matrice CI déclarée mais non exécutée localement), ni l'exécution sur GitHub Actions.
