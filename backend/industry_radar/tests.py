import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
import zipfile

from django.test import TestCase, SimpleTestCase, override_settings
import requests

from companies.models import Company
from .models import BusinessReport
from .services import (
    DartClient, DartError, collect_annual_report, report_period, validate_archive,
)
from .parsing import extract_blocks, parse_report
from .models import SourceBlock
from .ai_client import AIError, GMSClient
from .analysis import FIELDS, analyze_report, make_pack, validate_result
from .models import CompanySnapshot


def archive_bytes(name='report.xml', content='<DOCUMENT/>'):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as archive:
        archive.writestr(name, content)
    return output.getvalue()


class CollectorTests(TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.settings_override = override_settings(BASE_DIR=Path(self.directory.name) / 'backend')
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.row = {
            'corp_code': '01234567', 'rcept_no': '20250317000001',
            'rcept_dt': '20250317', 'report_nm': '사업보고서 (2024.12)',
        }
        self.client = Mock()
        self.client.filings.return_value = [self.row]
        self.client.get.side_effect = lambda endpoint, *a, **kw: (
            archive_bytes() if endpoint == 'document.xml' else {
                'corp_code': '01234567', 'corp_name': '테스트기업', 'status': '000',
            }
        )

    def collect(self):
        return collect_annual_report(
            self.client, '01234567', 2024, '20240101', '20261214',
        )

    def test_save_and_repeat_preserves_one_report(self):
        company, report, created = self.collect()
        self.assertTrue(created)
        self.assertEqual(report.period_end.isoformat(), '2024-12-31')
        self.assertEqual(report.filed_at_precision, 'date')
        self.assertEqual(report.analysis_state, 'pending')
        self.assertNotIn('crtfc_key', report.source_url)
        self.assertFalse(self.collect()[2])
        self.assertEqual(Company.objects.count(), 1)
        self.assertEqual(BusinessReport.objects.count(), 1)

    def test_correction_replaces_current_without_deleting_history(self):
        old = self.collect()[1]
        self.row.update(rcept_no='20250617000001', report_nm='[기재정정]사업보고서 (2024.12)')
        new = self.collect()[1]
        old.refresh_from_db()
        self.assertFalse(old.is_current)
        self.assertEqual(new.supersedes_id, old.pk)
        self.assertTrue(new.is_correction)
        self.assertEqual(BusinessReport.objects.count(), 2)

    def test_missing_year_writes_nothing(self):
        self.row['report_nm'] = '사업보고서 (2023.12)'
        with self.assertRaisesRegex(DartError, 'NOT_FOUND'):
            self.collect()
        self.assertFalse(Company.objects.exists())

    def test_changed_receipt_content_is_rejected(self):
        report = self.collect()[1]
        report.raw_sha256 = '0' * 64
        report.save()
        with self.assertRaisesRegex(DartError, 'CONTENT_CHANGED'):
            self.collect()

    def test_older_report_does_not_replace_current(self):
        self.collect()
        self.row['rcept_no'] = '20250316000001'
        with self.assertRaisesRegex(DartError, 'OLDER_REPORT'):
            self.collect()
        self.assertEqual(BusinessReport.objects.filter(is_current=True).count(), 1)

    def prepare_parse(self):
        self.client.get.side_effect = lambda endpoint, *a, **kw: (
            archive_bytes(content=SAMPLE_XML) if endpoint == 'document.xml' else {
                'corp_code': '01234567', 'corp_name': '테스트기업', 'status': '000',
            }
        )
        return self.collect()[1]

    def test_parser_repeat_and_provenance(self):
        report = self.prepare_parse()
        blocks, created = parse_report(report.rcept_no)
        self.assertTrue(created)
        self.assertEqual(len(blocks), 2)
        self.assertFalse(parse_report(report.rcept_no)[1])
        self.assertEqual(SourceBlock.objects.count(), 2)
        self.assertIn('xpath', blocks[0]['source_locator'])
        report.refresh_from_db()
        self.assertIsNone(report.active_parser_version)

    def test_parser_rejects_tampered_file(self):
        report = self.prepare_parse()
        report.raw_sha256 = '0' * 64
        report.save()
        with self.assertRaisesRegex(DartError, 'HASH_MISMATCH'):
            parse_report(report.rcept_no)
        self.assertFalse(SourceBlock.objects.exists())

    def test_recovered_intact_paragraph_can_be_verified_separately(self):
        content = SAMPLE_XML.replace('<P>제외</P>', '<P>제외 & 오류</P>', 1)
        blocks = extract_blocks(archive_bytes(content=content))
        self.assertEqual(blocks[0]['review_state'], 'ready')
        self.assertTrue(blocks[0]['source_locator']['isolated_original_paragraph_verified'])
        self.assertEqual(blocks[1]['review_state'], 'quarantined')

    def prepare_analysis(self):
        report = self.prepare_parse()
        parse_report(report.rcept_no)
        block = SourceBlock.objects.filter(report=report, kind='paragraph').first()
        block.text = '전기차 부품을 생산하고 판매합니다. ' * 8
        import hashlib
        block.text_sha256 = hashlib.sha256(block.text.encode()).hexdigest()
        block.save()
        client = Mock(model='test-llm', embedding_model='test-embedding',
                      base='https://example.test/v1', responses=False)
        pack = make_pack(report)
        result = sample_result(pack['passages'][0]['source_block_id'], '전기차 부품을 생산하고 판매합니다.')
        client.extract.return_value = (result, {'seconds': 0, 'usage': {}})
        client.embed.return_value = ([0.1] * 1536, {'seconds': 0, 'usage': {}})
        return report, client

    def test_analysis_saves_pending_and_repeat_does_not_call_ai(self):
        report, client = self.prepare_analysis()
        snapshot, created = analyze_report(report.rcept_no, client)
        self.assertTrue(created)
        self.assertEqual(snapshot.review_status, 'review_required')
        self.assertFalse(snapshot.is_active)
        self.assertFalse(analyze_report(report.rcept_no, client)[1])
        self.assertEqual(client.extract.call_count, 1)
        self.assertEqual(client.embed.call_count, 1)

    def test_embedding_failure_resumes_extraction_cache_on_manual_rerun(self):
        report, client = self.prepare_analysis()
        client.embed.side_effect = AIError('AI_HTTP_401_NO_RETRY')
        with self.assertRaisesRegex(AIError, 'HTTP_401'):
            analyze_report(report.rcept_no, client)
        self.assertFalse(CompanySnapshot.objects.exists())
        client.embed.side_effect = None
        snapshot, created = analyze_report(report.rcept_no, client)
        self.assertTrue(created)
        self.assertEqual(snapshot.review_status, 'review_required')
        self.assertEqual(client.extract.call_count, 1)
        self.assertEqual(client.embed.call_count, 2)

    def test_failed_quote_validation_does_not_embed_or_save_snapshot(self):
        report, client = self.prepare_analysis()
        client.extract.return_value[0]['main_business'][0]['evidence'][0]['quote'] = '없는 문장'
        with self.assertRaisesRegex(AIError, 'QUOTE_NOT_IN'):
            analyze_report(report.rcept_no, client)
        client.embed.assert_not_called()
        self.assertFalse(CompanySnapshot.objects.exists())

    def test_quarantined_sources_do_not_reach_ai(self):
        report = self.prepare_parse()
        parse_report(report.rcept_no)
        SourceBlock.objects.filter(report=report).update(review_state='quarantined')
        client = Mock()
        with self.assertRaisesRegex(AIError, 'NO_VERIFIED'):
            analyze_report(report.rcept_no, client)
        client.extract.assert_not_called()
        self.assertFalse(CompanySnapshot.objects.exists())


class DartSafetyTests(SimpleTestCase):
    def test_archive_path_traversal_rejected(self):
        with self.assertRaisesRegex(DartError, 'UNSAFE_PATH'):
            validate_archive(archive_bytes('../escape.xml'))

    def test_fiscal_year_is_not_filing_year(self):
        self.assertEqual(report_period('[기재정정]사업보고서 (2024.12)').year, 2024)
        self.assertIsNone(report_period('반기보고서 (2024.06)'))

    @patch('industry_radar.services.requests.get')
    def test_network_error_does_not_expose_key(self, get):
        get.side_effect = requests.Timeout('url?crtfc_key=SECRET')
        with self.assertRaisesRegex(DartError, '^DART_NETWORK_FAILURE$'):
            DartClient('SECRET').get('company.json', {})

    @patch('industry_radar.services.requests.get')
    def test_dart_rate_limit_stops(self, get):
        response = get.return_value.__enter__.return_value
        response.status_code = 200
        response.iter_content.return_value = [b'{"status":"020"}']
        with self.assertRaisesRegex(DartError, 'DART_020'):
            DartClient('SECRET').get('company.json', {})

    @patch('industry_radar.services.requests.get')
    def test_xml_entities_rejected(self, get):
        response = get.return_value.__enter__.return_value
        response.status_code = 200
        response.iter_content.return_value = [b'<!DOCTYPE x [<!ENTITY a SYSTEM "file:///secret">]><x/>']
        with self.assertRaisesRegex(DartError, 'UNSAFE_XML'):
            DartClient('SECRET').get('document.xml', {}, binary=True)


SAMPLE_XML = '''<DOCUMENT><DOCUMENT-NAME>사업보고서</DOCUMENT-NAME><BODY>
<TITLE>I. 회사의 개요</TITLE><P>제외</P>
<TITLE>II. 사업의 내용</TITLE><TITLE>1. 주요 제품</TITLE>
<P>전기차 <SPAN>부품</SPAN> 생산</P>
<TABLE><TR><TD COLSPAN="2">매출</TD><TD><P>100</P></TD></TR></TABLE>
<TITLE>III. 재무에 관한 사항</TITLE><P>제외</P></BODY></DOCUMENT>'''


class ParserSafetyTests(SimpleTestCase):
    def test_bare_ampersand_only_fragment_is_strictly_verified_without_recovery(self):
        content = SAMPLE_XML.replace('전기차', '전기차 E&M')
        blocks = extract_blocks(archive_bytes(content=content))
        self.assertEqual(blocks[0]['review_state'], 'ready')
        self.assertIn('E&M', blocks[0]['text'])
        self.assertEqual(blocks[0]['source_locator']['isolated_original_ampersands_escaped'], 1)
        self.assertFalse(blocks[0]['source_locator']['parsing']['errors'])

    def test_business_only_and_no_duplicate_table_paragraph(self):
        blocks = extract_blocks(archive_bytes(content=SAMPLE_XML))
        self.assertEqual(len(blocks), 2)
        self.assertTrue(all(block['review_state'] == 'ready' for block in blocks))
        self.assertEqual(blocks[1]['table_data']['rows'][0][0]['colspan'], '2')
        self.assertNotIn('제외', ' '.join(block['text'] for block in blocks))

    def test_repaired_xml_is_quarantined_and_text_preserved(self):
        content = SAMPLE_XML.replace('전기차', '전기차 & 배터리 <신 설>')
        blocks = extract_blocks(archive_bytes(content=content))
        self.assertTrue(all(block['review_state'] == 'quarantined' for block in blocks))
        self.assertIn('<신 설>', blocks[0]['text'])
        self.assertGreater(blocks[0]['source_locator']['parsing']['bare_ampersands_escaped'], 0)

    def test_parser_rejects_entity(self):
        content = '<!DOCTYPE DOCUMENT [<!ENTITY x SYSTEM "file:///secret">]>' + SAMPLE_XML
        with self.assertRaisesRegex(DartError, 'DTD_OR_ENTITY'):
            extract_blocks(archive_bytes(content=content))

    def test_ambiguous_main_document_rejected(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w') as archive:
            archive.writestr('a.xml', SAMPLE_XML)
            archive.writestr('b.xml', SAMPLE_XML)
        with self.assertRaisesRegex(DartError, 'NOT_UNIQUE'):
            extract_blocks(output.getvalue())


def sample_result(block_id=1, quote='전기차 부품 생산'):
    return {field: ([{
        'value': '전기차 부품 생산', 'stage': 'production_supply',
        'subject': 'parent', 'subject_name': None, 'event_date': None,
        'evidence': [{'source_block_id': block_id, 'quote': quote}],
    }] if field == 'main_business' else []) for field in FIELDS}


class AnalysisSafetyTests(SimpleTestCase):
    def setUp(self):
        self.pack = {'passages': [{'source_block_id': 1, 'text': '전기차 부품 생산'}],
                     'coverage': 'test_sample'}

    def test_literal_quote_passes_but_requires_semantic_review(self):
        checks = validate_result(sample_result(), self.pack)
        self.assertEqual(checks['semantic_review'], 'required')

    def test_wrong_source_id_rejected(self):
        with self.assertRaisesRegex(AIError, 'OUT_OF_SCOPE'):
            validate_result(sample_result(99), self.pack)

    def test_quote_outside_provided_fragment_rejected(self):
        with self.assertRaisesRegex(AIError, 'QUOTE_NOT_IN'):
            validate_result(sample_result(quote='전기차 부품 생산 ... 매출 발생'), self.pack)

    def test_invalid_event_date_rejected(self):
        result = sample_result()
        result['main_business'][0]['event_date'] = '2024-02-31'
        with self.assertRaisesRegex(AIError, 'EVENT_DATE'):
            validate_result(result, self.pack)

    def test_missing_evidence_rejected(self):
        result = sample_result()
        result['main_business'][0]['evidence'] = []
        with self.assertRaisesRegex(AIError, 'MISSING_EVIDENCE'):
            validate_result(result, self.pack)

    @patch.dict('os.environ', {'GMS_KEY': 'test-secret', 'GMS_BASE_URL': 'https://example.test/v1',
                              'LLM_MODEL': 'test-model', 'EMBEDDING_MODEL': 'test-embedding'})
    @patch('industry_radar.ai_client.requests.post')
    def test_secret_echo_never_returned(self, post):
        response = post.return_value.__enter__.return_value
        response.status_code = 200
        response.iter_content.return_value = [b'{"echo":"test-secret"}']
        with self.assertRaisesRegex(AIError, 'SECRET_ECHO'):
            GMSClient().request('responses', {})

    @patch.dict('os.environ', {'GMS_KEY': 'test-secret', 'GMS_BASE_URL': 'https://example.test/v1',
                              'LLM_MODEL': 'test-model', 'EMBEDDING_MODEL': 'test-embedding'})
    @patch('industry_radar.ai_client.requests.post')
    def test_timeout_has_no_automatic_retry(self, post):
        post.side_effect = requests.Timeout('test-secret')
        with self.assertRaisesRegex(AIError, '^AI_TIMEOUT_NO_RETRY$'):
            GMSClient().request('responses', {})
        self.assertEqual(post.call_count, 1)


@patch.dict('os.environ', {'GMS_KEY': 'test-secret', 'GMS_BASE_URL': 'https://example.test/v1',
                          'LLM_MODEL': 'test-model', 'EMBEDDING_MODEL': 'test-embedding'})
class GMSProtocolTests(SimpleTestCase):
    @patch('industry_radar.ai_client.requests.post')
    def test_auth_failure_is_safe_and_not_retried(self, post):
        response = post.return_value.__enter__.return_value
        response.status_code = 401
        with self.assertRaisesRegex(AIError, '^AI_HTTP_401_NO_RETRY$'):
            GMSClient().request('responses', {})
        response.iter_content.assert_not_called()
        self.assertEqual(post.call_count, 1)

    @patch.object(GMSClient, 'request')
    def test_chat_refusal_rejected(self, request):
        request.return_value = ({'choices': [{'finish_reason': 'stop',
                                 'message': {'refusal': 'refused', 'content': None}}]}, {})
        with self.assertRaisesRegex(AIError, 'REFUSAL_OR_INCOMPLETE'):
            GMSClient().extract([], {})

    @patch.object(GMSClient, 'request')
    def test_chat_compatible_response_accepted(self, request):
        request.return_value = ({'choices': [{'finish_reason': 'stop',
                                 'message': {'content': '{"ok":true}'}}]}, {})
        self.assertEqual(GMSClient().extract([], {})[0], {'ok': True})

    @patch.object(GMSClient, 'request')
    def test_responses_endpoint_and_completed_output(self, request):
        with patch.dict('os.environ', {'GMS_BASE_URL': 'https://example.test/v1/responses'}):
            client = GMSClient()
        request.return_value = ({'status': 'completed', 'output': [
            {'content': [{'type': 'output_text', 'text': '{"ok":true}'}]},
        ]}, {})
        self.assertEqual(client.extract([], {})[0], {'ok': True})
        self.assertEqual(request.call_args.args[0], 'responses')

    @patch.object(GMSClient, 'request')
    def test_dimension_mismatch_rejected(self, request):
        request.return_value = ({'data': [{'index': 0, 'embedding': [0.1] * 3}]}, {})
        with self.assertRaisesRegex(AIError, 'DIMENSION_OR_VALUE'):
            GMSClient().embed('사업')

    @patch.object(GMSClient, 'request')
    def test_nonfinite_vector_rejected(self, request):
        request.return_value = ({'data': [{'index': 0, 'embedding': [float('nan')] * 1536}]}, {})
        with self.assertRaisesRegex(AIError, 'DIMENSION_OR_VALUE'):
            GMSClient().embed('사업')
