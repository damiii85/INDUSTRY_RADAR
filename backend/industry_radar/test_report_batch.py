import json
import io
import zipfile
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from .management.commands.collect_report_batch import read_targets, BatchClient, Command
from .services import DartError
from .management.commands.prepare_report_batch import resolve_targets


class BatchPlanTests(SimpleTestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder/'targets.json'
        self.plan = dict(years=[2021, 2022], as_of='20261217', companies=[
            dict(corp_code='00164742', stock_code='005380', name='현대자동차')])

    def save(self):
        self.path.write_text(json.dumps(self.plan), encoding='utf-8')

    def test_duplicate_logical_year_is_rejected(self):
        self.plan['years'] = [2021, 2021]
        self.save()
        with self.assertRaises(ValueError):
            read_targets(self.path)

    def test_duplicate_company_is_rejected(self):
        self.plan['companies'] *= 2
        self.save()
        with self.assertRaises(ValueError):
            read_targets(self.path)

    def test_plan_never_calls_external_api(self):
        self.save()
        with patch('industry_radar.services.DartClient.get') as get:
            call_command('collect_report_batch', manifest=str(self.path))
        get.assert_not_called()

    def test_out_of_scope_year_is_rejected_before_collection(self):
        self.plan['years'] = [2026]
        self.save()
        with self.assertRaisesMessage(CommandError, 'BATCH_INVALID_MANIFEST'):
            call_command('collect_report_batch', manifest=str(self.path), apply=True)

    def test_filings_cache_is_reused_across_years_and_resume(self):
        with patch('industry_radar.services.DartClient.filings', return_value=[{'rcept_no':'1'}]) as fetch:
            first = BatchClient('test', self.plan['companies'][0], self.folder, '20261217')
            self.assertEqual(first.filings('00164742', '20210101', '20261217'), [{'rcept_no':'1'}])
            second = BatchClient('test', self.plan['companies'][0], self.folder, '20261217')
            self.assertEqual(second.filings('00164742', '20220101', '20261217'), [{'rcept_no':'1'}])
        fetch.assert_called_once()

    def test_filings_wrong_company_cannot_use_cached_inventory(self):
        client = BatchClient('test', self.plan['companies'][0], self.folder, '20261217')
        with self.assertRaisesMessage(DartError, 'DART_BATCH_SCOPE_MISMATCH'):
            client.filings('00106623', '20210101', '20261217')

    def test_stock_mismatch_is_not_cached(self):
        client = BatchClient('test', self.plan['companies'][0], self.folder, '20261217')
        with patch('industry_radar.services.DartClient.get', return_value={'stock_code':'000000'}):
            with self.assertRaisesMessage(DartError, 'DART_STOCK_CODE_MISMATCH'):
                client.profile()
        self.assertFalse((self.folder/'00164742-profile.json').exists())

    def test_quota_error_stops_before_second_year_and_preserves_progress(self):
        with patch('industry_radar.management.commands.collect_report_batch.collect_annual_report',
                   side_effect=DartError('DART_020')) as collect:
            with self.assertRaisesMessage(CommandError, 'DART_020'):
                Command(stdout=Mock()).run_batch(self.plan, self.folder, 'test', 10)
        self.assertEqual(collect.call_count, 1)
        saved = json.loads((self.folder/'progress.json').read_text(encoding='utf-8'))
        self.assertEqual(saved['00164742:2021']['error'], 'DART_020')

    def test_resume_skips_parsed_missing_and_failed_without_implicit_retry(self):
        self.plan['years'] = [2021, 2022, 2023]
        saved = {f'00164742:{year}': {'status': status}
                 for year, status in zip(self.plan['years'], ('parsed', 'missing', 'failed'))}
        (self.folder/'progress.json').write_text(json.dumps(saved))
        with patch('industry_radar.management.commands.collect_report_batch.collect_annual_report') as collect:
            Command(stdout=Mock()).run_batch(self.plan, self.folder, 'test', 10)
        collect.assert_not_called()

    def test_skip_existing_preserves_report_without_external_calls(self):
        self.plan['years'] = [2025]
        with patch('industry_radar.management.commands.collect_report_batch.BusinessReport') as report:
            report.objects.filter.return_value.first.return_value = SimpleNamespace(rcept_no='20260301000001')
            with patch('industry_radar.management.commands.collect_report_batch.collect_annual_report') as collect:
                Command(stdout=Mock()).run_batch(self.plan, self.folder, 'test', 10, skip_existing=True)
        collect.assert_not_called()
        saved = json.loads((self.folder / 'progress.json').read_text(encoding='utf-8'))
        self.assertEqual(saved['00164742:2025']['status'], 'existing')

    def test_legacy_fallback_preserves_initial_encoding_failure_and_version(self):
        self.plan['years'] = [2025]
        report = SimpleNamespace(rcept_no='20260301000001', raw_sha256='a' * 64,
                                 source_url='https://dart.fss.or.kr/example')
        prefix = 'industry_radar.management.commands.collect_report_batch.'
        with patch(prefix + 'collect_annual_report', return_value=(None, report, True)):
            with patch(prefix + 'parse_report', side_effect=[
                DartError('PARSER_UNSUPPORTED_ENCODING'),
                ([{'review_state': 'ready', 'kind': 'paragraph'}], True),
            ]) as parse:
                Command(stdout=Mock()).run_batch(self.plan, self.folder, 'test', 10,
                                                legacy_encoding_fallback=True)
        self.assertEqual(parse.call_args.kwargs, {'legacy_encoding': True})
        saved = json.loads((self.folder / 'progress.json').read_text(encoding='utf-8'))
        row = saved['00164742:2025']
        self.assertEqual(row['status'], 'parsed')
        self.assertEqual(row['initial_parser_error'], 'PARSER_UNSUPPORTED_ENCODING')
        self.assertEqual(row['parser_version'], 'business-xml-v3-cp949-v1')

    def test_legacy_fallback_never_retries_integrity_errors(self):
        self.plan['years'] = [2025]
        report = SimpleNamespace(rcept_no='20260301000001', raw_sha256='a' * 64,
                                 source_url='https://dart.fss.or.kr/example')
        prefix = 'industry_radar.management.commands.collect_report_batch.'
        with patch(prefix + 'collect_annual_report', return_value=(None, report, True)):
            with patch(prefix + 'parse_report', side_effect=DartError('PARSER_RAW_HASH_MISMATCH')) as parse:
                Command(stdout=Mock()).run_batch(self.plan, self.folder, 'test', 10,
                                                legacy_encoding_fallback=True)
        self.assertEqual(parse.call_count, 1)
        saved = json.loads((self.folder / 'progress.json').read_text(encoding='utf-8'))
        self.assertEqual(saved['00164742:2025']['status'], 'failed')


class TargetResolutionTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.csv = self.folder/'targets.csv'
        self.csv.write_text('stock_code,sampling_category\n005380,automotive_transport\n', encoding='utf-8')

    def archive(self, xml):
        result = io.BytesIO()
        with zipfile.ZipFile(result, 'w') as archive:
            archive.writestr('CORPCODE.xml', xml)
        return result.getvalue()

    def test_stock_mapping_uses_exact_identifier(self):
        xml = '<result><list><corp_code>00164742</corp_code><corp_name>현대자동차</corp_name><stock_code>005380</stock_code></list></result>'
        plan = resolve_targets(self.csv, self.archive(xml), '20261217')
        self.assertEqual(plan['companies'][0]['corp_code'], '00164742')
        self.assertEqual(plan['years'], [2021, 2022, 2023, 2024, 2025])

    def test_ambiguous_stock_is_not_guessed(self):
        row = '<list><corp_code>00164742</corp_code><stock_code>005380</stock_code></list>'
        with self.assertRaisesMessage(DartError, 'BATCH_STOCK_CODE_NOT_UNIQUE'):
            resolve_targets(self.csv, self.archive('<result>'+row+row+'</result>'), '20261217')

    def test_company_xml_entities_are_rejected(self):
        xml = '<!DOCTYPE result [<!ENTITY x SYSTEM "file:///secret">]><result/>'
        with self.assertRaisesMessage(DartError, 'BATCH_UNSAFE_COMPANY_XML'):
            resolve_targets(self.csv, self.archive(xml), '20261217')

    def test_invalid_manifest_leaves_no_output(self):
        self.csv.write_text('stock_code,sampling_category\n005380,a\n005380,a\n', encoding='utf-8')
        xml = '<result><list><corp_code>00164742</corp_code><corp_name>현대자동차</corp_name><stock_code>005380</stock_code></list></result>'
        archive = self.folder/'codes.zip'
        archive.write_bytes(self.archive(xml))
        output = self.folder/'manifest.json'
        with self.assertRaisesMessage(CommandError, 'BATCH_INVALID_TARGET_SOURCE'):
            call_command('prepare_report_batch', targets=str(self.csv), corp_codes=str(archive),
                         as_of='20261217', output=str(output))
        self.assertFalse(output.exists())
