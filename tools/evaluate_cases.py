"""Run versioned synthetic cases and explicit fault probes; no business/market benchmark claim."""
import argparse
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from iaf import __version__
from iaf.behavior import simulate
from iaf.calm import project
from iaf.design import build
from iaf.engine import fingerprint
from iaf.model import digest, read_json, FrameworkError
from iaf.pilot import Pilot, prepare
from iaf.service import replay
from iaf.store import Store, atomic_json


def set_path(value, path, replacement):
    current = value
    for part in path[:-1]:
        current = current[part]
    current[path[-1]] = deepcopy(replacement)


def review_request(record):
    return {'run': record['run'], 'outcome': 'approve', 'confirmed': True,
        'rationale': 'SYNTHETIC NEGATIVE PROBE ONLY: this approval must be refused.',
        'resolutions': {f['rule_id']: 'SYNTHETIC NEGATIVE PROBE ONLY; no real approval.'
            for f in record['findings'] if f['mandatory'] and f['method'] == 'human'
            and f['status'] in ('NOT_EVALUATED', 'FAIL', 'ADVISORY')}}


def write_readable_case(directory, case):
    data = case['input']; v = data['values']
    need = ['# ' + case['title'], '', '**CAS SYNTHÉTIQUE — aucune preuve plateforme.**', '',
        data['objective'], '', '## Faits fournis', '',
        '- Émetteur : ' + v['source'], '- Destinataire : ' + v['target'],
        '- Acceptation : ' + v['acceptance'],
        '- Délai déclaré : ' + str(v['deadline_ms']) + ' ms',
        '- Volume déclaré : ' + str(v['peak_per_minute']) + ' messages/minute',
        '', 'Les contrats, exemples, mécanismes déclarés et inconnues sont dans input.json.',
        'Ces faits constituent la même entrée pour les trois conditions du protocole humain.',
        '', '## Scénarios à examiner', '']
    need += ['- ' + t['name'] for t in case['traces']]
    (directory / 'need.md').write_text('\n'.join(need)+'\n', encoding='utf-8', newline='\n')
    worksheet = ['# Fiche de comparaison inspirée des axes ISA-M', '',
        '**Support rédigé pour cette évaluation, pas un export SAP ni une implémentation officielle.**',
        'Aucune session SAP Integration Assessment exécutée.', '',
        'Utiliser need.md et input.json comme faits communs. Ne pas déduire une technologie d’une donnée absente.', '',
        '| Axe de qualification | Réponse et justification humaines |', '|---|---|',
        '| Domaine d’intégration et frontières | À renseigner |',
        '| Style et use case | À renseigner |', '| Exigences et caractéristiques déterminantes | À renseigner |',
        '| Options technologiques et hypothèses | À renseigner |',
        '| Sécurité, exploitation et responsabilités | À renseigner |',
        '| Critères de choix et limites des recommandations | À renseigner |',
        '| Vérifications attendues et décisions | À renseigner |', '',
        'Références et périmètre de la comparaison : docs/evaluation-protocol.md.']
    (directory / 'isa-m-inspired-worksheet.md').write_text('\n'.join(worksheet)+'\n', encoding='utf-8', newline='\n')
    (directory / 'human-review.md').write_text(
        '# Revue indépendante à compléter\n\n'
        'Statut : NOT_RUN. Évaluateur, date et condition : à renseigner.\n\n'
        'Pour chacun des critères de docs/evaluation-protocol.md : score, référence dans le dossier, '
        'ambiguïtés et erreurs critiques. Ne pas traiter un test de schéma comme une preuve métier.\n\n'
        'Temps de préparation : non mesuré. Ressaisies : non mesurées. '
        'Conclusion sur le design : non évaluée.\n', encoding='utf-8', newline='\n')


def evaluate(output):
    if not __debug__:
        raise RuntimeError('Run acceptance checks without python -O')
    output = Path(output).resolve()
    if output.exists():
        raise ValueError('Use a new evaluation output directory')
    output.mkdir(parents=True)
    app = Pilot(output / 'projects', demonstration=True)
    rows = []
    for source in sorted((ROOT / 'evaluation/cases').glob('*.json')):
        case = read_json(source); data = case['input']; directory = output / case['id']; directory.mkdir()
        atomic_json(directory / 'input.json', data)
        atomic_json(directory / 'case-oracle.json', {k: v for k, v in case.items() if k != 'input'})
        start = time.perf_counter(); record = app.create(data); elapsed = time.perf_counter()-start
        assert record['mode'] == case['expected_mode'], case['id']
        assert record['ready_for_review'] == case['expected_ready_for_human_review'], case['id']
        assert not record['decisions'], 'The suite must not create positive approvals'
        export = app.export(record['id']); (directory / 'dossier-export.zip').write_bytes(export)
        with zipfile.ZipFile(io.BytesIO(export)) as archive:
            for name in ('DESIGN.md', 'architecture.calm.json', 'calm-projection.json'):
                (directory / name).write_bytes(archive.read(name))
        store = Store((app.project(record['id']) / record['history'][-1]['document']).parent / 'workspace')
        assert replay(store, record['run'])['identical']
        traces = []
        for t in case['traces']:
            trace = {'schema': 'behavior-trace/0.1', 'behavior_sha256': digest(record['proposal']['behavior']), 'events': t['events']}
            actual = simulate(record['proposal']['behavior'], trace)
            assert actual['state'] == t['expected_state'] and actual['business_success'] == t['expected_business_success'], t['name']
            traces.append({'name': t['name'], 'status': 'PASS', 'trace': trace, 'result': actual})
        atomic_json(directory / 'traces.json', traces)
        probes = []
        for fault in case['faults']:
            mutated = deepcopy(data); set_path(mutated, fault['path'], fault['value'])
            changed = app.create(mutated)
            assert changed['ready_for_review'] is False, fault['name']
            try:
                app.decide(changed['id'], review_request(changed))
            except FrameworkError as exc:
                assert exc.code == 'APPROVAL_BLOCKED', (fault['name'], exc.code)
            else:
                raise AssertionError('An invalid synthetic case was approved: ' + fault['name'])
            probes.append({'name': fault['name'], 'path': fault['path'], 'status': 'PASS',
                'readiness': changed['ready_for_review'], 'approval_error': 'APPROVAL_BLOCKED',
                'findings': [f for f in changed['findings'] if f['method'] == 'deterministic' and f['status'] in ('FAIL', 'NOT_EVALUATED')]})
        atomic_json(directory / 'fault-probes.json', probes)
        migration = None
        if 'normalized_observations' in case:
            brief, profile, options, justifications, behavior = prepare(data, record['id'])
            migrated = build(brief, profile, directory / 'migration-core',
                observations=case['normalized_observations'], classification='synthetic',
                options=options, justifications=justifications, behavior=behavior)
            doc = read_json(migrated['document']); architecture, projection = project(doc['proposal'])
            atomic_json(directory / 'migration.calm.json', architecture)
            atomic_json(directory / 'migration-projection.json', projection)
            atomic_json(directory / 'manual-reconciliation.json', case['manual_source_reconciliation'])
            assert doc['proposal']['source_observations']['equivalence'] == 'NOT_RUN'
            assert doc['proposal']['intent'] == record['proposal']['intent']
            migration = {'source_observations': 'PRESERVED', 'implicit_new_requirements': False,
                         'source_target_equivalence': 'NOT_RUN', 'reconciliation': 'HUMAN_REVIEW_REQUIRED',
                         'studio_semantic_source_import': 'NOT_IMPLEMENTED'}
        write_readable_case(directory, case)
        rows.append({'case': case['id'], 'project_id': record['id'], 'title': case['title'], 'status': 'PASS',
            'mode': record['mode'], 'ready_for_human_review': record['ready_for_review'],
            'mandatory_human_questions': sum(f['method'] == 'human' and f['mandatory'] and f['status'] in ('NOT_EVALUATED', 'FAIL', 'ADVISORY') for f in record['findings']),
            'traces_passed': len(traces), 'fault_probes_passed': len(probes),
            'technical_generation_seconds': round(elapsed, 3), 'generation_time_meaning': 'local diagnostic only; not architect time or productivity',
            'human_decision': 'NOT_RECORDED', 'business_validation': 'NOT_RUN', 'platform_execution': 'NOT_RUN',
            'migration': migration, 'limitations': case['limitations']})
    result = {'schema': 'iaf-case-evaluation/0.1', 'version': __version__, 'engine': fingerprint(),
        'classification': 'synthetic', 'cases': rows,
        'human_comparative_study': 'NOT_RUN', 'sap_integration_assessment_execution': 'NOT_RUN',
        'calm_cli_execution': 'NOT_RUN', 'calm_schema_validation': 'SEPARATE_OPTIONAL_CHECK',
        'market_differentiation': 'NOT_PROVEN', 'productivity_gain': 'NOT_MEASURED'}
    atomic_json(output / 'evaluation-results.json', result)
    report = ['# Résultats techniques sur les cas synthétiques', '',
        'Aucune évaluation humaine comparative ni exécution de plateforme. Aucun gain de productivité mesuré.', '',
        '| Cas | Résultat logiciel | Traces | Défauts bloqués | Questions humaines |', '|---|---|---:|---:|---:|']
    report += ['| '+r['title']+' | '+r['status']+' / '+r['mode']+' | '+str(r['traces_passed'])+' | '+str(r['fault_probes_passed'])+' | '+str(r['mandatory_human_questions'])+' |' for r in rows]
    report += ['', 'Le détail des défauts et traces est conservé par cas. Le temps technique est un diagnostic local, pas le temps de travail d’un architecte.',
        '', 'La migration conserve les observations et une réconciliation à effectuer. Studio n’effectue pas d’interprétation sémantique du document source.',
        '', 'Le protocole humain reste à exécuter : docs/evaluation-protocol.md. Les conclusions de positionnement sont dans docs/calm-assessment.md.']
    (output / 'RESULTATS.md').write_text('\n'.join(report)+'\n', encoding='utf-8', newline='\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.output), ensure_ascii=False, indent=2))
