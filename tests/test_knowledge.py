"""Chantier 1 — knowledge ingestion, retrieval and reference-control coverage."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from iaf.facets import load as load_facets, collect_facets
from iaf.knowledge import (KnowledgeIndex, check_source, ingest_markdown, ingest_reviews, ingest_confluence,
                           load_index, packaged_sources, reference_control_coverage, render_coverage, write_source)
from iaf.model import FrameworkError, read_json, digest
from iaf.decision_evaluation import evaluate

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / 'iaf/fixtures/architecture_benchmark/cases/sap-synchronous-order'


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_packaged_sources_are_valid_and_cover_six_styles(self):
        index = load_index()
        manifest = index.manifest()
        # D-07: the packaged base holds neutral references only; ISA-M (vendor) is an optional pack.
        self.assertEqual(set(manifest['sources']), {'eip-hohpe-woolf', 'iaf-reference-checklists'})
        for style in ('erp-sync-api', 'event-fanout', 'b2b-file-edi', 'esb-ipaas-migration',
                      'reference-data-transco', 'agentic-tooling'):
            self.assertGreaterEqual(len(index.controls_for_style(style)), 2, style)
        self.assertEqual(manifest['controls'], 30)
        for source in packaged_sources():
            self.assertEqual(source['classification'], 'public')
            self.assertTrue(source['reuse_limit'])

    def test_every_reference_attribute_is_a_known_facet(self):
        facets = load_facets()
        index = load_index()
        for entry in index.entries:
            for control in entry.get('controls', []):
                for wanted in control['required_attributes']:
                    self.assertTrue(facets.is_known(wanted['attribute']), wanted['attribute'])
            for facet in entry.get('facets', []):
                self.assertTrue(facets.is_known(facet), facet)

    def test_search_is_lexical_and_source_pinned(self):
        index = load_index()
        hits = index.search('idempotent receiver duplicate message')
        self.assertTrue(hits)
        self.assertEqual(hits[0]['entry_id'], 'eip.idempotent-receiver')
        self.assertTrue(hits[0]['url'].startswith('https://'))
        self.assertEqual(index.search('   '), [])
        only_events = index.search('ordering', styles=['event-fanout'])
        self.assertTrue(all('event-fanout' in index.entry(h['entry_id']).get('styles', []) for h in only_events))

    def test_coverage_reports_what_the_dossier_does_not_ask(self):
        index = load_index()
        assessment = read_json(CASE / 'assessment.json')
        coverage = reference_control_coverage(index, 'erp-sync-api', assessment['controls'], load_facets())
        by_id = {r['reference_control_id']: r for r in coverage['rows']}
        # The SAP case asks about ack (response-semantics), identity (idempotency-key) and contract (api-contract)
        self.assertEqual(by_id['ref.erp.ack']['status'], 'ADDRESSED')
        self.assertEqual(by_id['ref.erp.idempotency']['status'], 'PARTIALLY_ADDRESSED')
        self.assertEqual(by_id['ref.erp.contract']['status'], 'PARTIALLY_ADDRESSED')
        # ... and never about timeout, throughput, retry or secrets.
        for missing in ('ref.erp.timeout', 'ref.erp.throughput', 'ref.erp.retry', 'ref.erp.security'):
            self.assertEqual(by_id[missing]['status'], 'CONTROL_NOT_ADDRESSED', missing)
        self.assertGreaterEqual(coverage['summary']['not_addressed_p0_p1'], 3)
        text = render_coverage(coverage)
        self.assertIn('CONTROL_NOT_ADDRESSED', text)
        self.assertIn('neither a violation nor compliance', text)

    def test_evaluate_with_style_adds_reference_controls_and_forces_revision(self):
        assessment = read_json(CASE / 'assessment.json')
        decision = read_json(CASE / 'decision.json')
        result = evaluate(decision, CASE / 'source.pptx', assessment, style='erp-sync-api')
        self.assertIn('reference_controls', result)
        self.assertIn('REFERENCE_CONTROL_COVERAGE', result['method'])
        self.assertEqual(result['status'], 'REVISION_REQUIRED')
        self.assertEqual(result['reference_controls']['style'], 'erp-sync-api')
        with self.assertRaises(FrameworkError) as ctx:
            evaluate(decision, CASE / 'source.pptx', assessment, style='no-such-style')
        self.assertEqual(ctx.exception.code, 'STYLE_UNKNOWN')
        without = evaluate(decision, CASE / 'source.pptx', assessment)
        self.assertNotIn('reference_controls', without)

    def test_markdown_ingestion_reads_front_matter_and_pins_sha(self):
        pages = self.tmp / 'pages'
        pages.mkdir()
        (pages / 'ADR-OPSF-001.md').write_text('---\ntitle: ADR-OPSF-001 Secrets in vault\nlifecycle: declared_approved\nowner: integration-governance\nversion: 2\ntype: adr\nstyles: erp-sync-api, b2b-file-edi\nfacets: secret_storage\n---\n# ADR-OPSF-001\nAll integration secrets live in the vault.\n', encoding='utf-8', newline='\n')
        (pages / 'notes.md').write_text('# Working notes\nNo front matter here.\n', encoding='utf-8', newline='\n')
        source = ingest_markdown(pages, source_id='org-pages', issuer='Integration team')
        self.assertEqual(source['kind'], 'organization')
        adr = next(e for e in source['entries'] if e['type'] == 'adr')
        self.assertEqual(adr['lifecycle'], 'declared_approved')
        self.assertEqual(adr['owner'], 'integration-governance')
        self.assertEqual(adr['styles'], ['erp-sync-api', 'b2b-file-edi'])
        self.assertEqual(len(adr['sha256']), 64)
        notes = next(e for e in source['entries'] if e['id'].startswith('notes'))
        self.assertEqual(notes['lifecycle'], 'unknown')
        written = write_source(source, self.tmp / 'knowledge')
        self.assertEqual(written['authority'], 'DECLARED_NOT_AUTHENTICATED')
        index = load_index([self.tmp / 'knowledge'])
        self.assertIn('org-pages', index.manifest()['sources'])
        self.assertEqual(index.search('secrets vault')[0]['entry_id'], adr['id'])
        manifest = read_json(self.tmp / 'knowledge' / 'INDEX.json')
        self.assertEqual(manifest['sources']['org-pages']['sha256'], digest(source))

    def test_review_history_ingestion_requires_results(self):
        with self.assertRaises(FrameworkError) as ctx:
            ingest_reviews(self.tmp)
        self.assertEqual(ctx.exception.code, 'KNOWLEDGE_EMPTY')
        folder = self.tmp / 'review-workbench' / 'r-0123456789abcdef01234567' / 'reports'
        folder.mkdir(parents=True)
        (folder / 'result.json').write_text(json.dumps({
            'schema': 'architecture-decision-evaluation-result/0.1', 'id': 'r1', 'title': 'Synthetic EDI review',
            'status': 'REVISION_REQUIRED', 'candidate': 'sync', 'classification': 'synthetic',
            'risks': [{'option_id': 'sync', 'criterion_id': 'ack', 'issue': 'EVIDENCE_GAP'}], 'criteria': []}), encoding='utf-8', newline='\n')
        source = ingest_reviews(self.tmp, classification='synthetic')
        self.assertEqual(source['kind'], 'review_history')
        self.assertEqual(source['entries'][0]['type'], 'review')

    def test_confluence_ingestion_uses_env_token_and_fetch_stub(self):
        os.environ.pop('IAF_CONFLUENCE_TOKEN', None)
        with self.assertRaises(FrameworkError) as ctx:
            ingest_confluence('https://wiki.example.com', 'INT', source_id='c', issuer='x')
        self.assertEqual(ctx.exception.code, 'KNOWLEDGE_CREDENTIAL')
        os.environ['IAF_CONFLUENCE_TOKEN'] = 'secret'
        try:
            seen = {}

            def fetch(url, headers):
                seen['url'] = url
                seen['auth'] = headers['Authorization']
                return {'results': [{'id': '42', 'title': 'Standard: Secrets', 'version': {'number': 3},
                                     'body': {'storage': {'value': '<p>Secrets live in the vault.</p>'}},
                                     'metadata': {'labels': {'results': [{'name': 'adr'}, {'name': 'lifecycle:declared_approved'}]}},
                                     '_links': {'webui': '/pages/42'}}]}
            source = ingest_confluence('https://wiki.example.com', 'INT', source_id='c', issuer='x', fetch=fetch)
            self.assertIn('spaceKey=INT', seen['url'])
            self.assertEqual(seen['auth'], 'Bearer secret')
            entry = source['entries'][0]
            self.assertEqual(entry['type'], 'adr')
            self.assertEqual(entry['lifecycle'], 'declared_approved')
            self.assertEqual(entry['version'], '3')
            self.assertEqual(entry['url'], 'https://wiki.example.com/pages/42')
            self.assertNotIn('secret', json.dumps(source))
            with self.assertRaises(FrameworkError):
                ingest_confluence('http://wiki.example.com', 'INT', source_id='c', issuer='x', fetch=fetch)
        finally:
            os.environ.pop('IAF_CONFLUENCE_TOKEN', None)

    def test_invalid_sources_fail_closed(self):
        base = packaged_sources()[0]
        bad = dict(base, checked_on='2999-01-01')
        with self.assertRaises(FrameworkError):
            check_source(bad)
        dup = json.loads(json.dumps(base))
        dup['entries'].append(dict(dup['entries'][0]))
        with self.assertRaises(FrameworkError) as ctx:
            check_source(dup)
        self.assertEqual(ctx.exception.code, 'KNOWLEDGE_DUPLICATE')
        with self.assertRaises(FrameworkError):
            KnowledgeIndex([base, base])

    def test_facet_report_flags_unknown_and_alias(self):
        facets = load_facets()
        assessment = read_json(CASE / 'assessment.json')
        report = facets.report(collect_facets(assessment=assessment) + ['design.transco-master', 'totally_unknown'])
        rows = {r['facet']: r for r in report['rows']}
        self.assertEqual(rows['response-semantics']['status'], 'ALIAS')
        self.assertEqual(rows['response-semantics']['canonical'], 'ack_semantics')
        self.assertEqual(rows['design.transco-master']['status'], 'ALIAS')
        self.assertEqual(rows['design.transco-master']['canonical'], 'design.source_of_truth')
        self.assertEqual(rows['totally_unknown']['status'], 'UNKNOWN')
        self.assertEqual(facets.canonical('context.erp_write'), 'context.erp_write')


if __name__ == '__main__':
    unittest.main()
