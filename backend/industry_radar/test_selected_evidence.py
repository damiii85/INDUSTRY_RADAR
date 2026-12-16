from copy import deepcopy
from datetime import date
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from companies.models import Company
from .models import (
    BusinessCase, BusinessReport, CaseObservation, CompanySnapshot, SourceBlock,
)
from .parsing import parse_report
from .selected_evidence import apply_selection, prepare_selection
from .services import DartError
from .tests import archive_bytes
from .rag_services import source_window, complete_quote
from .models import RevenueStructure
from .revenue import structure_output


class SelectedEvidenceTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        override = override_settings(BASE_DIR=self.folder / 'backend')
        override.enable()
        self.addCleanup(override.disable)
        self.company = Company.objects.create(corp_code='12345678', name='선별 기업')
        self.text = (
            '정밀 부품을 생산합니다. 2025년 SOFC 양산을 시작하였습니다. '
            '2025년 연결재무제표 기준으로 연료전지 주기기 '
            '3,590억원(매출비중 79%) 및 장기유지보수서비스 '
            '958억원(매출비중 21%)입니다.'
        )
        raw = archive_bytes(content=(
            '<DOCUMENT><DOCUMENT-NAME>사업보고서</DOCUMENT-NAME><BODY>'
            '<TITLE>II. 사업의 내용</TITLE><TITLE>1. 사업의 개요</TITLE>'
            f'<P>{self.text}</P></BODY></DOCUMENT>'
        ))
        path = self.folder / 'data/raw/source.zip'
        path.parent.mkdir(parents=True)
        path.write_bytes(raw)
        self.report = BusinessReport.objects.create(
            company=self.company, fiscal_year=2025, period_end=date(2025, 12, 31),
            report_type='A001', rcept_no='20260318000001', filed_at=timezone.now(),
            report_name='사업보고서 (2025.12)', raw_path='source.zip',
            raw_sha256=hashlib.sha256(raw).hexdigest(),
            source_url='https://dart.fss.or.kr/test',
        )
        parse_report(self.report.rcept_no)
        block = SourceBlock.objects.get(report=self.report)
        proof = dict(receipt=self.report.rcept_no, block_key=block.block_key,
                     text_sha256=block.text_sha256, quote=self.text)
        self.manifest = dict(
            version='source-reviewed-selection-v1',
            snapshots=[dict(feature='정밀 부품 생산', subject='parent', proofs=[proof])],
            cases=[dict(
                corp_code=self.company.corp_code, case_key='selected-test',
                title='SOFC 양산', existing_business='정밀 부품', expansion_business='SOFC',
                observations=[dict(
                    receipt=self.report.rcept_no, event_key='source', product_label='SOFC',
                    stage='production_supply', event_date={'value': '2025', 'precision': 'year'},
                    production_confirmed=True, revenue_confirmed=None,
                    summary='양산 시작. 제품 매출 확인 불가.', proofs=[proof],
                )],
            )], revenues=[],
        )
        self.client = Mock(embedding_model='test-embedding')
        self.client.embed.return_value = ([0.1] * 1536, {})

    def test_plan_never_calls_ai_or_activates_source(self):
        prepared = prepare_selection(self.manifest)
        self.assertEqual(len(prepared['snapshots']), 1)
        self.client.embed.assert_not_called()
        self.report.refresh_from_db()
        self.assertIsNone(self.report.active_parser_version)
        self.assertEqual(CompanySnapshot.objects.count(), 0)

    def test_raw_tampering_blocks_selection(self):
        (self.folder / 'data/raw/source.zip').write_bytes(b'changed')
        with self.assertRaisesMessage(DartError, 'SELECTION_RAW_HASH_MISMATCH'):
            prepare_selection(self.manifest)

    def test_quote_invention_is_rejected(self):
        manifest = deepcopy(self.manifest)
        manifest['snapshots'][0]['proofs'][0]['quote'] = '제품 매출 100억원'
        with self.assertRaisesMessage(DartError, 'SELECTION_INVALID_QUOTE'):
            prepare_selection(manifest)

    def test_other_company_case_is_rejected(self):
        self.manifest['cases'][0]['corp_code'] = '87654321'
        with self.assertRaisesMessage(DartError, 'SELECTION_CASE_SCOPE_MISMATCH'):
            prepare_selection(self.manifest)

    def test_event_date_cannot_be_inferred_from_report_year(self):
        self.manifest['cases'][0]['observations'][0]['event_date']['value'] = '2024'
        with self.assertRaisesMessage(DartError, 'SELECTION_EVENT_DATE_NOT_SOURCED'):
            prepare_selection(self.manifest)

    def test_reapply_reuses_embedding_and_preserves_single_records(self):
        apply_selection(self.manifest, prepare_selection(self.manifest), self.client)
        result = apply_selection(self.manifest, prepare_selection(self.manifest), self.client)
        self.assertEqual(self.client.embed.call_count, 1)
        self.assertEqual(result['embedding_calls'], 0)
        self.assertEqual(CompanySnapshot.objects.count(), 1)
        self.assertEqual(BusinessCase.objects.count(), 1)
        self.assertEqual(CaseObservation.objects.count(), 1)
        self.assertIsNone(CaseObservation.objects.get().revenue_confirmed)

    def test_adding_reviewed_case_reuses_matching_public_snapshot_vector(self):
        apply_selection(self.manifest, prepare_selection(self.manifest), self.client)
        added = deepcopy(self.manifest['cases'][0])
        added['case_key'] = 'another-reviewed-case'
        self.manifest['cases'].append(added)
        result = apply_selection(self.manifest, prepare_selection(self.manifest), self.client)
        self.assertEqual(self.client.embed.call_count, 1)
        self.assertEqual(result['embedding_calls'], 0)
        self.assertEqual(BusinessCase.objects.count(), 2)

    def test_invalid_vector_publishes_nothing(self):
        self.client.embed.return_value = ([0.1] * 12, {})
        with self.assertRaises(ValueError):
            apply_selection(self.manifest, prepare_selection(self.manifest), self.client)
        self.assertEqual(CompanySnapshot.objects.count(), 0)
        self.assertEqual(BusinessCase.objects.count(), 0)
        self.report.refresh_from_db()
        self.assertIsNone(self.report.active_parser_version)

    def test_cached_embedding_does_not_bypass_fresh_source_check(self):
        prepared = prepare_selection(self.manifest)
        with patch('industry_radar.selected_evidence.prepare_selection',
                   side_effect=DartError('SELECTION_RAW_HASH_MISMATCH')):
            with self.assertRaisesMessage(DartError, 'SELECTION_RAW_HASH_MISMATCH'):
                apply_selection(self.manifest, prepared, self.client)
        self.assertEqual(CompanySnapshot.objects.count(), 0)

    def test_persisted_fact_changes_are_not_silently_accepted(self):
        apply_selection(self.manifest, prepare_selection(self.manifest), self.client)
        CompanySnapshot.objects.update(feature_text='수정된 사실')
        with self.assertRaisesMessage(DartError, 'SELECTION_PERSISTED_SELECTION_DIFFERS'):
            apply_selection(self.manifest, prepare_selection(self.manifest), self.client)

    def add_revenue(self):
        proof = deepcopy(self.manifest['snapshots'][0]['proofs'][0])
        self.manifest['revenues'] = [dict(
            proof=proof, year=2025, segments=[
                dict(label='연료전지 주기기', amount='3590', reported_share='79'),
                dict(label='장기유지보수서비스', amount='958', reported_share='21'),
            ],
        )]

    def test_rounded_revenue_does_not_become_product_attribution_or_exact_ratio(self):
        self.add_revenue()
        apply_selection(self.manifest, prepare_selection(self.manifest), self.client)
        structure = RevenueStructure.objects.get()
        self.assertIsNone(structure.total_revenue)
        self.assertEqual(structure.unit_multiplier, 100000000)
        self.assertTrue(all(segment.case_id is None
                            for segment in structure.segments.all()))
        self.assertTrue(all(segment['calculated_share'] is None
                            for segment in structure_output(structure)['segments']))

    def test_other_segment_amount_is_not_accepted_just_because_it_occurs_in_quote(self):
        self.add_revenue()
        self.manifest['revenues'][0]['segments'][0]['amount'] = '958'
        self.manifest['revenues'][0]['segments'][0]['reported_share'] = '21'
        with self.assertRaisesMessage(DartError, 'SELECTION_REVENUE_VALUE_MISMATCH'):
            prepare_selection(self.manifest)

    def test_rounded_revenue_cannot_gain_exact_total_on_reapply(self):
        self.add_revenue()
        apply_selection(self.manifest, prepare_selection(self.manifest), self.client)
        RevenueStructure.objects.update(total_revenue='4548')
        with self.assertRaisesMessage(DartError, 'SELECTION_PERSISTED_SELECTION_DIFFERS'):
            apply_selection(self.manifest, prepare_selection(self.manifest), self.client)


class SourceWindowTests(SimpleTestCase):
    def test_model_citation_ending_before_predicate_includes_complete_sentence(self):
        text = ('앞 문장입니다. 수분산PU 제품은 개발 중입니다. '
                'PUD 제품은 2026년 이후 양산을 목표로 개발하고 있습니다.')
        quote = '수분산PU 제품은 개발 중입니다. PUD 제품은 2026년 이후'
        self.assertEqual(complete_quote(text, quote),
                         '수분산PU 제품은 개발 중입니다. '
                         'PUD 제품은 2026년 이후 양산을 목표로 개발하고 있습니다.')

    def test_citation_completion_never_reads_beyond_retrieved_text(self):
        text = '수소엔진발전기도 상용화 하는데 성공하였습니다.'
        self.assertEqual(complete_quote(text, '상용화 하는데 성공하였습니다.'), text)

    def test_incomplete_future_statement_is_not_given_to_model(self):
        excerpt = dict(before='공시에는 ', highlight='친환경 제품을 판매합니다.',
                       after=' 수분산 PU는 개발 중입니다. PUD는 2026년 이후',
                       trailing_omitted=True)
        text = source_window(excerpt)
        self.assertIn('수분산 PU는 개발 중입니다.', text)
        self.assertNotIn('2026년', text)
        self.assertIn(excerpt['highlight'], text)

    def test_truncated_continuation_without_sentence_end_is_removed(self):
        excerpt = dict(before='', highlight='양산을 시작하였습니다.',
                       after=' 다음 제품은 2027년', trailing_omitted=True)
        self.assertEqual(source_window(excerpt), excerpt['highlight'])

    def test_complete_source_end_and_decimal_numbers_are_preserved(self):
        excerpt = dict(before='', highlight='양산을 시작했습니다.',
                       after=' 비중은 3.5%입니다. 다음 개발', trailing_omitted=True)
        self.assertEqual(source_window(excerpt),
                         '양산을 시작했습니다. 비중은 3.5%입니다.')
        excerpt['trailing_omitted'] = False
        self.assertEqual(source_window(excerpt),
                         excerpt['highlight'] + excerpt['after'])
