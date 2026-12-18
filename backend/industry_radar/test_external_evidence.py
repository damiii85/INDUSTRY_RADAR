from types import SimpleNamespace
from unittest.mock import patch
from io import StringIO
from django.core.management import call_command

from django.test import SimpleTestCase, TestCase
from lxml import etree
import requests
from rest_framework.test import APIClient

from companies.models import Company
from .external_evidence import (
    ExternalDataError, collect_patents, collect_statistic, get_body, kipris_xml,
    public_date, save_snapshot,
)
from .models import CompanyEvidenceSnapshot


class ExternalClientTests(SimpleTestCase):
    def test_secure_transport_errors_do_not_expose_request_or_key(self):
        with patch('industry_radar.external_evidence.requests.get',
                   side_effect=requests.RequestException('https://example.test?key=secret-value')):
            with self.assertRaisesMessage(ExternalDataError, 'EXTERNAL_NETWORK_FAILURE'):
                get_body('https://example.test', {'key': 'secret-value'}, 'secret-value')

    @patch.dict('os.environ', {'KIPRIS_API_KEY': 'test-only-secret'})
    def test_operation_specific_key_and_route_and_unsafe_xml(self):
        xml = b'<response><header><successYN>Y</successYN><resultCode>00</resultCode></header></response>'
        with patch('industry_radar.external_evidence.get_body', return_value=xml) as request:
            kipris_xml('applicantNameSearchInfo', {'applicant': '검증'})
            self.assertIn('/openapi/rest/', request.call_args.args[0])
            self.assertIn('accessKey', request.call_args.args[1])
            self.assertNotIn('ServiceKey', request.call_args.args[1])
            kipris_xml('getBibliographyDetailInfoSearch', {'applicationNumber': '1020050050026'})
            self.assertIn('ServiceKey', request.call_args.args[1])
        with patch('industry_radar.external_evidence.get_body',
                   return_value=b'<!DOCTYPE root [<!ENTITY x SYSTEM "file:///secret">]><root/>'):
            with self.assertRaisesMessage(ExternalDataError, 'KIPRIS_UNSAFE_XML'):
                kipris_xml('applicantNameSearchInfo', {})

    def test_date_formats_include_provider_time_suffix_without_guessing_invalid_dates(self):
        self.assertEqual(public_date('2024/01/02 00:00:00'), '2024-01-02')
        self.assertEqual(public_date('20240102'), '2024-01-02')
        self.assertIsNone(public_date('20240231'))

    @patch('industry_radar.external_evidence.kipris_xml')
    def test_name_search_remains_candidate_and_personal_fields_are_not_persisted(self, query):
        query.side_effect = [etree.fromstring(b'<response><PatentUtilityInfo><ApplicationNumber>10-2024-0000001</ApplicationNumber></PatentUtilityInfo></response>'),
                             etree.fromstring('''<response><biblioSummaryInfo><applicationNumber>1020240000001</applicationNumber><inventionTitle>정밀 베어링</inventionTitle><openDate>2025/01/02 00:00:00</openDate></biblioSummaryInfo><applicantInfo><name>검증기업</name><code>12345</code><address>미공개 주소</address></applicantInfo><astrtCont>베어링 초록</astrtCont><ipcNumber>F16C</ipcNumber></response>'''.encode())]
        result = collect_patents(SimpleNamespace(name='검증기업(주)'), 1)
        self.assertEqual(query.call_args_list[0].args[1]['applicant'], '검증기업')
        self.assertEqual(result['mapping_status'], 'CANDIDATE')
        self.assertFalse(result['score_eligible'])
        self.assertNotIn('address', str(result))
        self.assertEqual(result['patents'][0]['public_date'], '2025-01-02')

    def stat_rows(self, robot=False):
        return [{'ORG_ID': '401' if robot else '101',
                 'TBL_ID': 'DT_401001_001' if robot else 'DT_1F02001',
                 'ITM_ID': 'T001' if robot else 'T10',
                 'C1': 'A04' if robot else '00', **({} if robot else {'C2': 'C'}),
                 'PRD_DE': str(year), 'PRD_SE': 'A', 'DT': value,
                 'UNIT_NM': '백만원' if robot else '2020＝100'}
                for year, value in [(2024, '100'), (2025, '110')]]

    @patch('industry_radar.external_evidence.get_body')
    def test_statistics_fullwidth_unit_normalization_and_real_period_change(self, request):
        import json
        request.return_value = json.dumps(self.stat_rows()).encode()
        result = collect_statistic('national_manufacturing')
        self.assertEqual(result['latest_yoy_percent'], '10.00')
        self.assertFalse(result['score_eligible'])
        rows = self.stat_rows()
        rows[0]['PRD_DE'] = '2023'
        request.return_value = json.dumps(rows).encode()
        self.assertIsNone(collect_statistic('national_manufacturing')['latest_yoy_percent'])

    @patch('industry_radar.external_evidence.get_body')
    def test_unreviewed_robot_classification_does_not_publish_growth_rate(self, request):
        import json
        request.return_value = json.dumps(self.stat_rows(robot=True)).encode()
        result = collect_statistic('robot_parts_software')
        self.assertIsNone(result['latest_yoy_percent'])
        self.assertEqual(result['comparison_status'], 'classification_review_required')

    @patch('industry_radar.external_evidence.get_body')
    def test_wrong_region_unit_or_missing_value_is_rejected(self, request):
        import json
        for field, value, error in [('C1', '22', 'KOSIS_SERIES_SCOPE_MISMATCH'),
                                    ('UNIT_NM', '달러', 'KOSIS_UNIT_MISMATCH'),
                                    ('DT', '-', 'KOSIS_VALUE_UNAVAILABLE')]:
            rows = self.stat_rows()
            rows[0][field] = value
            request.return_value = json.dumps(rows).encode()
            with self.assertRaisesMessage(ExternalDataError, error):
                collect_statistic('national_manufacturing')

    @patch('industry_radar.external_evidence.get_body')
    def test_electronics_and_semiconductor_series_require_their_own_classification(self, request):
        import json
        for scope, code in [('electronics_manufacturing', 'C26'), ('semiconductor_manufacturing', 'C261')]:
            rows = self.stat_rows()
            for row in rows:
                row['C2'] = code
            request.return_value = json.dumps(rows).encode()
            result = collect_statistic(scope)
            self.assertEqual(result['latest_yoy_percent'], '10.00')
            self.assertEqual(result['scope'], scope)
            self.assertEqual(request.call_args.args[1]['objL2'], code)
            rows[0]['C2'] = 'C'
            request.return_value = json.dumps(rows).encode()
            with self.assertRaisesMessage(ExternalDataError, 'KOSIS_SERIES_SCOPE_MISMATCH'):
                collect_statistic(scope)


class CompanyEvidenceAPITests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(corp_code='00123456', name='검증기업')
        self.client = APIClient()
        self.url = f'/api/companies/{self.company.pk}/research-evidence/'
        self.payload = {'patents': [{'title': '검증', 'public_date': '2025-01-01',
                                      'mapping_status': 'CANDIDATE'}], 'sample_count': 1,
                        'mapping_status': 'CANDIDATE', 'score_eligible': False}

    @patch('industry_radar.external_evidence.requests.get')
    def test_public_get_uses_only_stored_data_and_content_is_idempotent(self, network):
        row, created = save_snapshot(self.company, 'kipris', 'company-name-sample', self.payload)
        self.assertTrue(created)
        self.assertFalse(save_snapshot(self.company, 'kipris', 'company-name-sample', self.payload)[1])
        result = self.client.get(self.url)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data['patents']['data']['sample_count'], 1)
        self.assertFalse(result.data['score_eligible'])
        network.assert_not_called()

    def test_collection_after_historical_cutoff_and_future_publication_are_not_leaked(self):
        self.payload['patents'][0]['public_date'] = '2099-01-01'
        save_snapshot(self.company, 'kipris', 'company-name-sample', self.payload)
        self.assertEqual(self.client.get(self.url).data['patents']['data']['patents'], [])
        self.assertIsNone(self.client.get(self.url, {'as_of': '2020-01-01'}).data['patents'])

    def test_tampered_snapshot_and_unknown_query_are_rejected(self):
        row, _ = save_snapshot(self.company, 'kipris', 'company-name-sample', self.payload)
        CompanyEvidenceSnapshot.objects.filter(pk=row.pk).update(payload={'secret': 'tampered'})
        self.assertIsNone(self.client.get(self.url).data['patents'])
        self.assertEqual(self.client.get(self.url, {'secret': 'not-allowed'}).status_code, 400)
        self.assertEqual(self.client.get(self.url, {'as_of': '2099-01-01'}).status_code, 400)

    def test_national_context_does_not_fall_back_to_old_regional_data(self):
        save_snapshot(self.company, 'kosis', 'daegu_manufacturing', {'scope': 'daegu_manufacturing'})
        self.assertEqual(self.client.get(self.url).data['statistics'], [])
        save_snapshot(self.company, 'kosis', 'national_manufacturing', {'scope': 'national_manufacturing'})
        rows = self.client.get(self.url).data['statistics']
        self.assertEqual([row['data']['scope'] for row in rows], ['national_manufacturing'])

    def test_new_industry_scopes_only_appear_for_the_company_they_were_collected_for(self):
        for scope in ('electronics_manufacturing', 'semiconductor_manufacturing'):
            save_snapshot(self.company, 'kosis', scope, {'scope': scope})
        rows = self.client.get(self.url).data['statistics']
        self.assertEqual([row['data']['scope'] for row in rows], ['electronics_manufacturing', 'semiconductor_manufacturing'])
        other = Company.objects.create(corp_code='99999999', name='다른기업')
        self.assertEqual(self.client.get(f'/api/companies/{other.pk}/research-evidence/').data['statistics'], [])

    @patch('industry_radar.management.commands.collect_company_evidence.collect_patents')
    @patch('industry_radar.management.commands.collect_company_evidence.collect_statistic')
    def test_collection_command_only_collects_explicit_statistic_scope(self, statistic, patent):
        statistic.return_value = {'scope': 'semiconductor_manufacturing', 'points': []}
        call_command('collect_company_evidence', corp_codes=[self.company.corp_code],
                     only_statistics=True, statistics_scopes=['semiconductor_manufacturing'], stdout=StringIO())
        statistic.assert_called_once_with('semiconductor_manufacturing')
        patent.assert_not_called()
        self.assertEqual(list(CompanyEvidenceSnapshot.objects.values_list('scope_key', flat=True)), ['semiconductor_manufacturing'])

    @patch('industry_radar.management.commands.collect_company_evidence.collect_patents')
    @patch('industry_radar.management.commands.collect_company_evidence.collect_statistic')
    def test_patent_only_command_does_not_attach_unrelated_industrial_statistics(self, statistic, patent):
        patent.return_value = {'patents': [], 'sample_count': 0}
        call_command('collect_company_evidence', corp_codes=[self.company.corp_code],
                     only_patents=True, stdout=StringIO())
        statistic.assert_not_called()
        patent.assert_called_once_with(self.company, 2)
