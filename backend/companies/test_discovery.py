"""Catalog browsing must prioritize useful records without hiding the rest."""

from datetime import datetime, timezone
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from industry_radar.models import BusinessReport
from .models import Company


class CompanyDiscoveryTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.client = APIClient()
        self.short = Company.objects.create(corp_code='00000001', name='가')
        self.listed = Company.objects.create(
            corp_code='00000002', name='나상장', stock_code='000020', industry_code='2612',
        )
        self.collected = Company.objects.create(
            corp_code='00000003', name='하자동차', stock_code='000030', industry_code='303',
        )
        self.other = Company.objects.create(
            corp_code='00000004', name='자동차부품', industry_code='30321',
        )
        self.report(self.collected, '20260301000001')
        self.report(self.other, '20260301000002')

    def report(self, company, receipt, **changes):
        return BusinessReport.objects.create(**{
            'company': company, 'fiscal_year': 2025, 'period_end': '2025-12-31',
            'report_type': 'A001', 'rcept_no': receipt,
            'filed_at': datetime(2026, 3, 1, tzinfo=timezone.utc),
            'source_url': f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}',
            **changes,
        })

    def test_browse_prioritizes_collected_then_listed_and_keeps_short_names(self):
        result = self.client.get('/api/companies/').data
        self.assertEqual(result['count'], 4)
        self.assertEqual([row['id'] for row in result['results']], [
            self.collected.pk, self.other.pk, self.listed.pk, self.short.pk,
        ])

    def test_withdrawn_and_old_reports_do_not_count_as_current_data(self):
        self.report(self.short, '20260301000003', is_withdrawn=True)
        self.report(self.listed, '20260301000004', is_current=False)
        result = self.client.get('/api/companies/', {'has_reports': True}).data
        self.assertEqual({row['id'] for row in result['results']}, {
            self.collected.pk, self.other.pk,
        })
        self.assertEqual(result['filters']['summary']['report_companies'], 2)

    def test_name_order_is_explicit_but_exact_search_still_wins(self):
        self.assertEqual(self.client.get('/api/companies/', {
            'ordering': 'name',
        }).data['results'][0]['id'], self.short.pk)
        self.assertEqual(self.client.get('/api/companies/', {
            'q': '가',
        }).data['results'][0]['id'], self.short.pk)

    def test_group_matches_codes_with_different_precision_and_combines_filters(self):
        response = self.client.get('/api/companies/', {
            'industry_group': '30', 'has_reports': True, 'year': 2025,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 2)
        for company in response.data['results']:
            self.assertEqual(company['industry_group'], '30')
            self.assertEqual(company['industry_name'], '자동차·트레일러 제조')
        self.collected.refresh_from_db()
        self.assertEqual(self.collected.industry_code, '303')

    def test_unknown_codes_remain_browsable_without_name_based_guesses(self):
        Company.objects.create(corp_code='00000005', name='반도체기업', industry_code='invalid')
        Company.objects.create(corp_code='00000006', name='정밀산업', industry_code='300000')
        response = self.client.get('/api/companies/', {'industry_group': 'unknown'})
        self.assertEqual(response.data['count'], 3)
        self.assertTrue(all(row['industry_name'] == '분류 미확인' for row in response.data['results']))
        self.assertEqual(self.client.get('/api/companies/', {'industry_group': '30'}).data['count'], 2)

    @patch('requests.get')
    @patch('requests.post')
    def test_counts_cover_the_catalog_even_when_results_are_filtered(self, post, get):
        response = self.client.get('/api/companies/', {'q': '하자동차', 'has_reports': True})
        self.assertEqual(response.data['count'], 1)
        filters = response.data['filters']
        self.assertEqual(filters['summary'], {'total_companies': 4, 'report_companies': 2})
        groups = {row['value']: row for row in filters['industry_groups']}
        self.assertEqual(groups['30']['count'], 2)
        self.assertEqual(groups['30']['report_count'], 2)
        self.assertEqual(groups['26']['report_count'], 0)
        post.assert_not_called()
        get.assert_not_called()

    def test_new_filters_reject_invalid_values(self):
        for params in ({'industry_group': '3'}, {'industry_group': 'fake'}, {'ordering': 'sql'}):
            with self.subTest(params=params):
                self.assertEqual(self.client.get('/api/companies/', params).status_code, 400)

    def test_year_filter_does_not_duplicate_a_company(self):
        self.report(self.collected, '20250301000001', fiscal_year=2024, period_end='2024-12-31')
        response = self.client.get('/api/companies/', {'industry_group': '30', 'year': 2025})
        self.assertEqual(response.data['count'], 2)
