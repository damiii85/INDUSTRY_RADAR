from copy import deepcopy
from datetime import date
import hashlib
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from companies.models import Company
from .models import BusinessReport, RevenueStructure, SourceBlock
from .parsing import parse_report
from .tests import archive_bytes


class HistoricalRevenueTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        settings = override_settings(BASE_DIR=self.root / 'backend')
        settings.enable()
        self.addCleanup(settings.disable)
        company = Company.objects.create(corp_code='12345678', name='과거 자료 검증기업')
        text = '회사의 2024년 연결기준 매출 중 제품부문은 100억원(80%), 서비스부문은 25억원(20%)입니다. 공시 원문의 연간 매출 근거입니다.'
        raw = archive_bytes(content='<DOCUMENT><DOCUMENT-NAME>사업보고서</DOCUMENT-NAME><BODY>'
            '<TITLE>II. 사업의 내용</TITLE><TITLE>1. 사업의 개요</TITLE>'
            f'<P>{text}</P></BODY></DOCUMENT>')
        self.raw_path = self.root / 'data/raw/source.zip'
        self.raw_path.parent.mkdir(parents=True)
        self.raw_path.write_bytes(raw)
        report = BusinessReport.objects.create(company=company, fiscal_year=2024,
            period_end=date(2024, 12, 31), report_type='A001', rcept_no='20250317000001',
            filed_at=timezone.now(), raw_path='source.zip', raw_sha256=hashlib.sha256(raw).hexdigest(),
            source_url='https://dart.fss.or.kr/test')
        parse_report(report.rcept_no)
        block = SourceBlock.objects.get(report=report)
        self.manifest = {'version': 'reviewed-historical-revenue-v1', 'rows': [{
            'review_notes': ['명시적 출처 대조를 마친 테스트 자료'],
            'proofs': [{'block_key': block.block_key, 'text_sha256': block.text_sha256, 'quote': text}],
            'payload': {'rcept_no': report.rcept_no, 'period_start': '2024-01-01', 'period_end': '2024-12-31',
                'period_kind': 'annual', 'accounting_scope': 'consolidated', 'accounting_basis': 'test',
                'classification_basis': 'business', 'coverage_status': 'partial', 'currency': 'KRW',
                'unit_multiplier': 100000000, 'segments': [
                    {'label': '제품부문', 'revenue': '100', 'reported_share': '80', 'amount_precision': 'approximate'}]}}]}
        self.path = self.root / 'review.json'

    def run_review(self, apply=False, manifest=None):
        self.path.write_text(json.dumps(manifest or self.manifest, ensure_ascii=False), encoding='utf-8')
        output = StringIO()
        call_command('review_historical_revenue', manifest=str(self.path), apply=apply, stdout=output)
        return json.loads(output.getvalue())

    def test_plan_has_no_writes_and_apply_is_idempotent(self):
        self.assertFalse(self.run_review()['saved'])
        self.assertEqual(RevenueStructure.objects.count(), 0)
        self.assertTrue(self.run_review(True)['results'][0]['created'])
        self.assertFalse(self.run_review(True)['results'][0]['created'])
        row = RevenueStructure.objects.get()
        self.assertEqual(row.review_status, 'approved')
        self.assertIsNone(row.reviewed_by)
        self.assertTrue(list((self.root / 'data/processed/historical-revenue').glob('before-*.json')))

    def test_bad_source_or_values_never_write(self):
        for field in ('quote', 'text_sha256', 'negative'):
            manifest = deepcopy(self.manifest)
            if field == 'negative':
                manifest['rows'][0]['payload']['segments'][0]['revenue'] = '-1'
            else:
                manifest['rows'][0]['proofs'][0][field] = 'not-in-source'
            with self.assertRaises(CommandError):
                self.run_review(True, manifest)
            self.assertEqual(RevenueStructure.objects.count(), 0)
        self.raw_path.write_bytes(b'tampered raw')
        with self.assertRaises(CommandError):
            self.run_review(True)

    def test_existing_approved_values_are_not_overwritten(self):
        self.run_review(True)
        changed = deepcopy(self.manifest)
        changed['rows'][0]['payload']['segments'][0]['revenue'] = '99'
        with self.assertRaises(CommandError):
            self.run_review(True, changed)
        self.assertEqual(str(RevenueStructure.objects.get().segments.get().revenue), '100.000000')
