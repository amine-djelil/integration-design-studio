"""Render a reviewable acceptance pack from successful recorded evidence; never sign it."""
import argparse
import hashlib
import html
import json
from pathlib import Path


def report(output):
    output=Path(output)
    result=json.loads((output/'acceptance/qualification-summary.json').read_text(encoding='utf-8'))
    criteria=json.loads((output/'acceptance/requirements-evidence.json').read_text(encoding='utf-8'))
    if result['status']!='PASS' or any(x['status']!='PASS' for x in criteria):raise ValueError('Acceptance is incomplete')
    scope_sha=result['scope_sha256']
    coverage=json.loads((output/'code-coverage.json').read_text(encoding='utf-8'))['totals']
    line=round(100*coverage['covered_lines']/coverage['num_statements'],2)
    branch=round(100*coverage['covered_branches']/coverage['num_branches'],2)
    tests=(output/'tests.txt').read_text(encoding='utf-8')
    if '\nOK\n' not in tests:raise ValueError('Test suite did not pass')
    proof_hash=hashlib.sha256((output/'acceptance/qualification-summary.json').read_bytes()).hexdigest()
    distinct=json.loads((output/'acceptance/contract-distinctness.json').read_text(encoding='utf-8'))
    distinct_count=sum(r['distinct_payloads'] for r in distinct)
    rows=[['Témoins de contrat distincts (cas/payload)',distinct_count],['Cas métiers',result['business_cases']],['Scénarios HTTP exécutés',result['http_scenarios']],
          ['Comparaisons de contrat',result['differential_contract_checks']],['Préfixes légaux explorés',result['exhaustive_legal_prefixes']],
          ['Extensions illégales rejetées',result['illegal_event_extensions_rejected']],
          ['Vues CALM validées',result['calm_views_validated']],['Révisions et rejeux',result['revision_cases']],
          ['Fautes de composants détectées',result['explicit_fault_seeds_detected']],['Patrons hors contrat refusés',result['unsupported_patterns_rejected']],
          ['Critères de recette',str(len(criteria))+'/'+str(len(criteria))],
          ['Lignes du code instrumenté',str(line)+' %'],['Branches du code instrumenté',str(branch)+' %']]
    md=['# Recette automatisée — IAF Studio 1.2','','Résultat logiciel : **PASS sur le périmètre déclaré**. Signature utilisateur : **non renseignée**.','',
        '| Mesure | Résultat |','|---|---:|']
    md+=['| '+str(a)+' | '+str(b)+' |' for a,b in rows]
    md+=['','## Critères et preuves','','| Exigence | Résultat | Observé |','|---|---|---:|']
    md+=['| '+c['id']+' — '+c['requirement']+' | '+c['status']+' | '+str(c['observed'])+' |' for c in criteria]
    md+=['','## Portée exacte','',
         'La couverture des critères est complète pour ce registre de recette. La couverture du code instrumenté est une autre mesure, affichée avec ses valeurs réelles ; elle n’est pas déclarée égale à 100 %.',
         'Les tests réalisent des appels loopback HTTP et des commits SQLite. Les deux enveloppes ne représentent pas des plateformes iPaaS.',
         'L’exploration exhaustive est limitée à deux patrons, treize événements et un à cinq essais. Les temps de production et les arbitrages métier ne sont pas signés par les tests.',
         '', 'Les lanceurs Explorer-les-cas créent les 18 exemples éditables sous le compte utilisateur ; leurs décisions sont initialement vides.',
         '', 'Résumé : acceptance/qualification-summary.json. Journaux par cas : acceptance/http/. Code instrumenté : code-coverage-html/index.html.',
         '', 'Empreinte du résumé de preuves : '+proof_hash,'Empreinte du périmètre : '+scope_sha]
    (output/'RECETTE.md').write_text('\n'.join(md)+'\n',encoding='utf-8', newline='\n')
    cells=''.join('<tr><td>'+html.escape(str(a))+'</td><td>'+html.escape(str(b))+'</td></tr>' for a,b in rows)
    checks=''.join('<tr><td>'+html.escape(c['id']+' — '+c['requirement'])+'</td><td>'+c['status']+'</td><td>'+str(c['observed'])+'</td></tr>' for c in criteria)
    page='''<!doctype html><html lang="fr"><meta charset="utf-8"><title>Recette IAF 1.2</title><style>body{font:16px system-ui;color:#193340;max-width:1000px;margin:40px auto;padding:20px}table{border-collapse:collapse;width:100%;margin:24px 0}td,th{padding:10px;border-bottom:1px solid #dde5e8;text-align:left}h1{color:#146579}.pass{background:#e1f3e9;padding:18px}code{overflow-wrap:anywhere}</style><h1>Recette automatisée IAF Studio 1.2</h1><p class="pass">PASS — périmètre de recette exécuté. Signature utilisateur non renseignée.</p><table>'''+cells+'''</table><h2>Exigences et preuves</h2><table>'''+checks+'''</table><p>Les critères de recette et la couverture de code sont des mesures distinctes. Le laboratoire utilise HTTP loopback et SQLite ; aucun produit iPaaS natif n’est exécuté.</p><p>Exploration exhaustive : deux patrons, 13 événements, budgets de 1 à 5 essais.</p><p><a href="acceptance/qualification-summary.json">Résumé des preuves</a> · <a href="acceptance/designs/RESULTATS.md">Les 18 dossiers</a> · <a href="code-coverage-html/index.html">Couverture du code</a> · <a href="RECETTE_A_VALIDER.md">Formulaire de validation</a></p><p>La validation du besoin métier et des décisions de production appartient au propriétaire.</p><p>Empreinte du résumé : <code>'''+proof_hash+'''</code></p></html>'''
    (output/'RECETTE.html').write_text(page,encoding='utf-8', newline='\n')
    form='''# Acceptation du périmètre logiciel — à compléter par le propriétaire

Statut : NON SIGNÉ. Ce formulaire ne constitue pas une ArchitectureDecision.

Version : IAF Studio 1.2.0
Empreinte du résumé des preuves : '''+proof_hash+'''
Empreinte du périmètre : '''+scope_sha+'''

- [ ] J’ai pris connaissance du catalogue de 18 cas et des critères de recette.
- [ ] J’ai examiné les résultats automatisés et leurs exclusions explicites.
- [ ] J’accepte cette version pour le périmètre de conception et de laboratoire décrit.

Nom :
Date :
Décision (accepter / refuser / accepter avec réserves explicites) :
Réserves :

Cette validation accepte le logiciel sur ce périmètre. Elle ne déclare pas une
qualification Workato/Boomi/SAP/MuleSoft, un SLA de production ou une approbation
métier de tous les dossiers futurs. Les vérifications reproductibles sont déjà
automatisées ; elles n’ont pas à être répétées à la main pour signer ce formulaire.
'''
    (output/'RECETTE_A_VALIDER.md').write_text(form,encoding='utf-8', newline='\n')
    return {'code_lines_percent':line,'code_branches_percent':branch,'criteria_passed':len(criteria),'signature':'NOT_PROVIDED'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True)
    print(report(p.parse_args().output))
