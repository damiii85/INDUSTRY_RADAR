from datetime import date, datetime
from unittest.mock import Mock

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from companies.models import Company
from .financials import annual_accounts, collect_financial_snapshot
from .models import BusinessReport
from .services import DartError


class AnnualFinancialTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(corp_code='00126380', name='테스트 기업')
        self.make_report(2024, '20250311001085')
        self.report = self.make_report(2025, '20260310002820')
        self.client = APIClient()

    def make_report(self, year, receipt, **kwargs):
        return BusinessReport.objects.create(
            company=self.company, fiscal_year=year, period_end=date(year, 12, 31),
            report_type='A001', rcept_no=receipt,
            filed_at=timezone.make_aware(datetime(year + 1, 3, 10)),
            source_url=f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}', **kwargs,
        )

    def row(self, account, current, previous, **kwargs):
        return {'account_id': f'ifrs-full_{account}', 'sj_div': 'IS',
                'rcept_no': self.report.rcept_no, 'corp_code': self.company.corp_code,
                'bsns_year': '2025', 'reprt_code': '11011', 'currency': 'KRW',
                'thstrm_amount': current, 'frmtrm_amount': previous, **kwargs}

    def test_annual_snapshot_and_public_comparisons(self):
        provider = Mock()
        provider.get.return_value = {'status': '000', 'list': [
            self.row('Revenue', '1,250', '1000'), self.row('CostOfSales', '850', '750'),
        ]}
        self.assertTrue(collect_financial_snapshot(provider, self.report, 'CFS')[1])
        self.assertFalse(collect_financial_snapshot(provider, self.report, 'CFS')[1])
        endpoint = f'/api/companies/{self.company.pk}/financials/'
        past = self.client.get(endpoint, {'year': 2025, 'as_of': '2025-12-31'})
        self.assertIsNone(past.data['financial_metrics'])
        response = self.client.get(endpoint, {'year': 2025, 'as_of': '2026-03-12'})
        self.assertEqual(response.status_code, 200)
        result = response.data['financial_metrics']
        self.assertEqual(result['revenue_growth_percent'], '25.00')
        self.assertEqual(result['cost_ratio_percent'], '68.00')
        self.assertEqual(result['cost_ratio_change_pp'], '-7.00')

    def test_rejects_wrong_filing_or_conflicting_statement_values(self):
        incorrect = self.row('Revenue', '1250', '1000', rcept_no='20260311002820')
        with self.assertRaisesMessage(DartError, 'FINANCIAL_REPORT_MISMATCH'):
            annual_accounts(self.report, {'status': '000', 'list': [incorrect]})
        with self.assertRaisesMessage(DartError, 'FINANCIAL_AMBIGUOUS_ACCOUNT'):
            annual_accounts(self.report, {'status': '000', 'list': [
                self.row('Revenue', '1250', '1000'),
                self.row('Revenue', '1500', '1000', sj_div='CIS'),
            ]})

    def test_zero_denominator_is_missing_instead_of_zero_growth(self):
        provider = Mock()
        provider.get.return_value = {'status': '000', 'list': [self.row('Revenue', '100', '0')]}
        collect_financial_snapshot(provider, self.report, 'OFS')
        response = self.client.get(f'/api/companies/{self.company.pk}/financials/',
                                   {'year': 2025, 'as_of': '2026-03-12'})
        metrics = response.data['financial_metrics']
        self.assertEqual(metrics['scope'], 'OFS')
        self.assertIsNone(metrics['revenue_growth_percent'])
        self.assertIsNone(metrics['cost_ratio_percent'])
