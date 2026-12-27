"""D-07 — the packaged knowledge base only ships controls traced to neutral references."""
import copy
from pathlib import Path
import unittest

from iaf.knowledge import (NEUTRAL_NATURES, PACKAGED, check_source, load_index, load_sources,
                           reference_control_coverage, render_coverage)
from iaf.model import FrameworkError

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / 'examples' / 'knowledge'


class PackagedSourcingTests(unittest.TestCase):
    def setUp(self):
        self.sources = {s['id']: s for s in load_sources([PACKAGED])}

    def test_every_packaged_control_cites_a_neutral_normative_reference(self):
        controls = [c for s in self.sources.values() for e in s['entries'] for c in e.get('controls', [])]
        self.assertEqual(len(controls), 35)
        for control in controls:
            with self.subTest(control=control['id']):
                refs = control['references']
                self.assertTrue(any(r['nature'] in NEUTRAL_NATURES and not r.get('informative') for r in refs))
                self.assertTrue(all(r['nature'] in NEUTRAL_NATURES for r in refs))
                self.assertTrue(all(r['url'].startswith('https://') for r in refs))
                self.assertEqual(control['priority_basis'], 'proposed_by_iaf')
                self.assertNotIn('Contrôle de référence IAF dérivé du style', control.get('rationale', ''))
                self.assertNotIn('IAF reference control derived from the style', control.get('rationale', ''))

    def test_packaged_sources_are_neutral_and_claim_no_approval(self):
        for source in self.sources.values():
            self.assertEqual(source['kind'], 'market_reference')
            self.assertNotIn('declared_approved', {e.get('lifecycle') for e in source['entries']})
        self.assertNotIn('sap-isa-m', self.sources)

    def test_validation_refuses_unsourced_or_vendor_controls_in_the_packaged_base(self):
        source = copy.deepcopy(self.sources['iaf-reference-checklists'])
        control = source['entries'][0]['controls'][0]
        check_source(source, packaged=True)
        bare = copy.deepcopy(source); bare['entries'][0]['controls'][0].pop('references')
        vendor = copy.deepcopy(source)
        vendor['entries'][0]['controls'][0]['references'].append({**control['references'][0], 'nature': 'vendor'})
        informative_only = copy.deepcopy(source)
        informative_only['entries'][0]['controls'][0]['references'] = [{**control['references'][0], 'informative': True}]
        unmarked = copy.deepcopy(source); unmarked['entries'][0]['controls'][0].pop('priority_basis')
        approved = copy.deepcopy(self.sources['eip-hohpe-woolf']); approved['entries'][0]['lifecycle'] = 'declared_approved'
        for bad in (bare, vendor, informative_only, unmarked, approved):
            with self.assertRaises(FrameworkError) as caught:
                check_source(bad, packaged=True)
            self.assertEqual(caught.exception.code, 'KNOWLEDGE_UNSOURCED')
        check_source(bare)  # the same content is acceptable in an organization pack

    def test_reference_dates_and_links_are_checked(self):
        source = copy.deepcopy(self.sources['iaf-reference-checklists'])
        source['entries'][0]['controls'][0]['references'][0]['checked_on'] = '2999-01-01'
        with self.assertRaises(FrameworkError):
            check_source(source)
        source = copy.deepcopy(self.sources['iaf-reference-checklists'])
        source['entries'][0]['controls'][0]['references'][0]['url'] = 'http://example.org'
        with self.assertRaises(FrameworkError):
            check_source(source)


class OptionalPacksTests(unittest.TestCase):
    def test_example_packs_load_and_extend_the_base(self):
        index = load_index([EXAMPLES])
        manifest = index.manifest()
        self.assertEqual(manifest['controls'], 50)
        self.assertEqual(manifest['sources']['sap-isa-m']['kind'], 'vendor_reference')
        self.assertEqual(manifest['sources']['iaf-example-organization-controls']['kind'], 'organization')
        isam = next(s for s in load_sources([EXAMPLES]) if s['id'] == 'sap-isa-m')
        ids = {e['id'] for e in isam['entries']}
        self.assertFalse(any(i.startswith('isam.domain.') for i in ids))
        self.assertTrue({'isam.style.process', 'isam.style.data', 'isam.style.analytics', 'isam.style.user', 'isam.style.thing'} <= ids)

    def test_a_vendor_pack_cannot_be_dropped_into_the_packaged_directory_rules(self):
        isam = next(s for s in load_sources([EXAMPLES]) if s['id'] == 'sap-isa-m')
        with self.assertRaises(FrameworkError):
            check_source(isam, packaged=True)


class MigrationControlTests(unittest.TestCase):
    def test_a_dossier_with_only_cutover_and_contracts_leaves_the_evidence_questions_open(self):
        index = load_index()
        controls = [{'id': 'C' + str(n), 'required_facts': [{'attribute': a}]} for n, a in
                    enumerate(('cutover_strategy', 'schema_versioning', 'api_contract'))]
        rows = {r['reference_control_id']: r for r in
                reference_control_coverage(index, 'esb-ipaas-migration', controls)['rows']}
        self.assertEqual(len(rows), 7)
        asked = {c['id']: {a['attribute'] for a in c['required_attributes']}
                 for s in load_sources([PACKAGED]) for e in s['entries'] for c in e.get('controls', [])
                 if c['id'].startswith('ref.mig.')}
        self.assertEqual(sum(len(v) for v in asked.values()), len(set().union(*asked.values())))
        for name in ('baseline', 'regression', 'proof_coverage', 'behaviours', 'completion'):
            self.assertEqual(rows['ref.mig.' + name]['status'], 'CONTROL_NOT_ADDRESSED', name)


class CoverageReportTests(unittest.TestCase):
    def test_report_shows_references_nature_and_proposed_priority(self):
        index = load_index()
        result = reference_control_coverage(index, 'erp-sync-api', [])
        row = next(r for r in result['rows'] if r['reference_control_id'] == 'ref.erp.errors')
        self.assertEqual(row['priority_basis'], 'proposed_by_iaf')
        self.assertEqual(row['references'][0]['title'], 'RFC 9457 Problem Details for HTTP APIs')
        text = render_coverage(result)
        self.assertIn('RFC 9457 Problem Details for HTTP APIs, Document entier [standard]', text)
        self.assertIn('(proposed by IAF)', text)
        self.assertIn('https://www.rfc-editor.org/rfc/rfc9457', text)
        self.assertIn('[draft standard, informative]', text)
        org = reference_control_coverage(load_index([EXAMPLES]), 'event-fanout', [])
        example = next(r for r in org['rows'] if r['reference_control_id'] == 'org.example.event.ack')
        self.assertEqual(example['priority_basis'], 'organization')
        self.assertIn('(no reference cited)', render_coverage(org))


if __name__ == '__main__':
    unittest.main()
