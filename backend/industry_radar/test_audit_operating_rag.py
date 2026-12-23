import hashlib
import io
import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from unittest.mock import Mock, patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from benchmark.test_recommendations import RecommendationFixture
from .audit_operating import audit_research_source, save_audit_research
from .company_rag import retrieve_company, suggested_company_questions
from .financials import financial_hash
from .models import CompanyFinancialSnapshot, ReportOperatingFact, SourceBlock
from .services import DartError
from companies.models import Company


class AuditOperatingRagTests(RecommendationFixture, TestCase):
    def setUp(self):
        self.build_fixture()
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.settings_override = override_settings(BASE_DIR=Path(self.directory.name) / 'backend')
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.report = self.later
        self.report.report_type = 'AUDIT'
        self.report.save()
        self.params = {'company_id': self.company.pk, 'years': [2024],
                       'as_of': date(2025, 12, 31), 'question': '연구개발비는 얼마인가요?'}
        self.xml = '''<DOCUMENT>
<P>제23기 2024년 01월 01일부터 2024년 12월 31일까지 제22기 2023년 01월 01일부터 2023년 12월 31일까지 참고기업 (단위 : 원)</P>
<TABLE>
<TR><TE>과목</TE><TE>제23(당)기</TE><TE>제22(전)기</TE></TR>
<TR><TE ACODE="12100000010000">매출액</TE><TE>2,000</TE><TE/><TE>1,000</TE><TE/></TR>
<TR><TE ACODE="12200000010000">매출원가</TE><TE>1,000</TE><TE/><TE>500</TE><TE/></TR>
<TR><TE>경상연구개발비</TE><TE>200</TE><TE/><TE>100</TE><TE/></TR>
</TABLE>
</DOCUMENT>'''
        self.write_archive(self.xml)

    def write_archive(self, xml, encoding='utf-8'):
        stream = io.BytesIO()
        with ZipFile(stream, 'w') as archive:
            archive.writestr('audit.xml', xml.encode(encoding))
        raw = stream.getvalue()
        path = Path(self.directory.name) / 'data/raw' / self.report.raw_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        self.report.raw_sha256 = hashlib.sha256(raw).hexdigest()
        self.report.save()

    def publish(self):
        blocks, manifest = audit_research_source(self.report)
        return save_audit_research(self.report, blocks, manifest)

    def test_verified_audit_cells_are_added_idempotently_without_replacing_sources(self):
        old_text = self.block.text
        self.assertEqual(self.publish(), 1)
        self.assertEqual(self.publish(), 0)
        self.assertEqual(ReportOperatingFact.objects.count(), 1)
        self.block.refresh_from_db()
        self.assertEqual(self.block.text, old_text)
        fact = ReportOperatingFact.objects.get()
        self.assertEqual(fact.reported_value, '200')
        self.assertEqual(fact.column_index, 1)
        self.assertEqual(fact.unit, '원')

    def test_research_search_contains_current_amount_unit_scope_and_original_receipt(self):
        self.publish()
        rows = retrieve_company(self.params)
        self.assertEqual(rows[0]['proof']['source_kind'], 'operating')
        self.assertIn('경상연구개발비: 200 원', rows[0]['text'])
        self.assertIn('별도', rows[0]['text'])
        self.assertIn('2024년', rows[0]['text'])
        self.assertEqual(rows[0]['proof']['company_id'], self.company.pk)
        self.assertEqual(rows[0]['proof']['source_url'], self.report.source_url)
        self.assertTrue(rows[0]['proof']['source_id'].startswith('operating:'))
        self.assertIsNone(rows[0]['proof']['source_block_id'])
        self.assertNotIn('같은 항목으로 간주하지 않습니다', rows[0]['text'])

    def test_legacy_korean_archive_keeps_exact_cell_and_unit_verification(self):
        self.write_archive(self.xml, 'cp949')
        self.assertEqual(self.publish(), 1)
        self.assertIn('경상연구개발비: 200 원', retrieve_company(self.params)[0]['text'])

    def test_period_unit_header_can_be_a_separate_table(self):
        xml = self.xml.replace('<P>', '<TABLE><TR><TE>').replace('</P>', '</TE></TR></TABLE>')
        self.write_archive(xml)
        self.assertEqual(self.publish(), 1)
        self.assertEqual(ReportOperatingFact.objects.get().unit_block.kind, 'table')

    def test_unverified_period_currency_or_company_are_not_published(self):
        for before, after in (('단위 : 원', '단위 : 천원'), ('참고기업', '다른기업'),
                              ('제23(당)기', '제23기'), ('2024년 01월', '2022년 01월')):
            with self.subTest(after=after):
                self.write_archive(self.xml.replace(before, after))
                with self.assertRaises(DartError):
                    self.publish()
                self.assertFalse(ReportOperatingFact.objects.exists())

    def test_changed_archive_is_rejected(self):
        self.report.raw_sha256 = '0' * 64
        self.report.save()
        with self.assertRaisesMessage(DartError, 'OPERATING_ARCHIVE_MISMATCH'):
            self.publish()

    def test_dtd_or_recovered_xml_is_not_promoted_to_ready(self):
        for xml in ('<!DOCTYPE DOCUMENT><DOCUMENT/>', self.xml.replace('</TABLE>', '')):
            self.write_archive(xml)
            with self.assertRaises(DartError):
                self.publish()
            self.assertFalse(ReportOperatingFact.objects.exists())

    def test_modified_table_or_unit_source_is_excluded_from_rag(self):
        self.publish()
        fact = ReportOperatingFact.objects.select_related('block', 'unit_block').get()
        for block in (fact.block, fact.unit_block):
            original = block.text
            block.text += ' 변경'
            block.save()
            self.assertFalse(any(row['proof']['source_kind'] == 'operating'
                                 for row in retrieve_company(self.params)))
            block.text = original
            block.save()

    def test_wrong_year_company_and_cutoff_do_not_leak_research_facts(self):
        self.publish()
        for changes in ({'years': [2022]}, {'company_id': self.company.pk + 100},
                        {'as_of': date(2024, 1, 1)}):
            rows = retrieve_company({**self.params, **changes})
            self.assertFalse(any(row['proof']['source_kind'] == 'operating' for row in rows))

    def test_financial_and_operating_handles_do_not_collide(self):
        self.publish()
        payload = {'currency': 'KRW', 'accounts': {'revenue': {'current': '2000', 'previous': '1000'}}}
        CompanyFinancialSnapshot.objects.create(
            report=self.report, scope='OFS', **payload, source_hash=financial_hash(payload),
        )
        rows = retrieve_company({**self.params, 'question': '매출액과 연구개발비'})
        handles = [row['source_block_id'] for row in rows]
        self.assertEqual(len(handles), len(set(handles)))
        self.assertIn('financial', {row['proof']['source_kind'] for row in rows})
        self.assertIn('operating', {row['proof']['source_kind'] for row in rows})

    def test_research_suggestion_requires_usable_verified_metric(self):
        question = '공시에서 확인되는 연구개발비와 산정 범위는 무엇인가요?'
        self.assertNotIn(question, suggested_company_questions(self.params))
        self.publish()
        self.assertIn(question, suggested_company_questions(self.params))
        SourceBlock.objects.filter(block_key='b900000').update(text_sha256='0' * 64)
        self.assertNotIn(question, suggested_company_questions(self.params))

    def test_stored_research_command_dry_run_does_not_write_or_call_dart(self):
        with patch('industry_radar.management.commands.collect_audit_reports.DartClient') as client:
            call_command('collect_audit_reports', corp_code=self.company.corp_code,
                         research_from_stored=True, stdout=io.StringIO())
            client.assert_not_called()
        self.assertFalse(ReportOperatingFact.objects.exists())
        self.assertFalse(SourceBlock.objects.filter(block_key='b900001').exists())

    def test_both_companies_research_facts_reach_answer_with_separate_scope_note(self):
        self.publish()
        peer = Company.objects.create(corp_code='00876543', name='비교기업')
        report = RecommendationFixture.report(self, peer, 2024, '20250317000002')
        section = ['II. 사업의 내용', '연구개발활동']
        unit_text = '(단위: 백만원)'
        unit = SourceBlock.objects.create(
            report=report, parser_version='test-parser', block_key='unit', order=10,
            kind='paragraph', section_path=section, text=unit_text,
            text_sha256=hashlib.sha256(unit_text.encode()).hexdigest(), review_state='ready',
        )
        text = '연구개발비용 합계 6,000'
        block = SourceBlock.objects.create(
            report=report, parser_version='test-parser', block_key='rd', order=11,
            kind='table', section_path=section, text=text,
            text_sha256=hashlib.sha256(text.encode()).hexdigest(), review_state='quarantined',
            table_data={'rows': [[{'text': '연구개발비용 합계'}, {'text': '6,000'}]]},
        )
        ReportOperatingFact.objects.create(
            block=block, unit_block=unit, metric_key='research-cost', label='연구개발비용 합계',
            reported_value='6,000', unit='백만원', scope='연결', row_index=0, column_index=1,
        )
        provider = Mock(model='test-rd', base='https://example.test', responses=True)

        def answer(messages, schema):
            rows = json.loads(messages[1]['content'])['passages']
            rows = [row for row in rows if row['source_kind'] == 'operating']
            return {'answerable': True, 'claims': [{
                'statement': row['company_name'] + ': ' + row['text'].splitlines()[1],
                'source_block_id': row['source_block_id'], 'quote': row['text'].splitlines()[1],
            } for row in rows]}, {}

        provider.extract.side_effect = answer
        client = APIClient()
        client.force_authenticate(self.user)
        with patch('industry_radar.rag_services.GMSClient', return_value=provider):
            result = client.post('/api/radar/company-chat/', {
                **self.params, 'peer_id': peer.pk, 'external_ai_consent': True,
            }, format='json')
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data['comparison_status'], 'both_grounded')
        self.assertEqual(len(result.data['comparison_notes']), 1)
        self.assertIn('산정 범위', result.data['comparison_notes'][0])
        self.assertEqual({proof['company_id'] for proof in result.data['citations']},
                         {self.company.pk, peer.pk})
