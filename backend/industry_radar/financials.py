"""Verified annual OpenDART income statement metrics."""

from decimal import Decimal
import hashlib
import json
import re

from .models import BusinessReport, CompanyFinancialSnapshot
from .report_selection import selected_report_ids
from .services import DartError


ACCOUNT_NAMES = {
    'ifrs-full_Revenue': 'revenue',
    'ifrs-full_CostOfSales': 'cost_of_sales',
}


def amount(value):
    if value is None or value in ('', '-'):
        return None
    if not isinstance(value, str) or not re.fullmatch(
        r'-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)', value,
    ):
        raise DartError('FINANCIAL_INVALID_AMOUNT')
    normalized = value.replace(',', '')
    if len(normalized.lstrip('-')) > 25:
        raise DartError('FINANCIAL_INVALID_AMOUNT')
    return str(int(normalized))


def annual_accounts(report, data):
    if data.get('status') == '013':
        return None
    rows = data.get('list')
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise DartError('FINANCIAL_INVALID_RESPONSE')

    # Some filings present the same account in both statements. Compare the
    # values before deduplicating and prefer the statement covering both accounts.
    statements = {'IS': {}, 'CIS': {}}
    seen = {}
    for row in rows:
        key = ACCOUNT_NAMES.get(row.get('account_id'))
        statement = row.get('sj_div')
        if key is None or statement not in statements:
            continue
        if (row.get('rcept_no') != report.rcept_no
                or row.get('corp_code') != report.company.corp_code
                or row.get('bsns_year') != str(report.fiscal_year)
                or row.get('reprt_code') != '11011'):
            raise DartError('FINANCIAL_REPORT_MISMATCH')
        currency = row.get('currency') or ''
        if not isinstance(currency, str) or not re.fullmatch(r'[A-Z]{3}', currency):
            raise DartError('FINANCIAL_INVALID_CURRENCY')
        current, previous = amount(row.get('thstrm_amount')), amount(row.get('frmtrm_amount'))
        if current is None:
            continue
        values = (currency, current, previous)
        if key in seen and seen[key] != values:
            raise DartError('FINANCIAL_AMBIGUOUS_ACCOUNT')
        seen[key] = values
        statements[statement][key] = {
            'account_id': row['account_id'], 'statement': statement,
            'current': current, 'previous': previous,
            'current_label': str(row.get('thstrm_nm') or '')[:100],
            'previous_label': str(row.get('frmtrm_nm') or '')[:100],
        }
    accounts = max(statements.values(), key=lambda row: ('revenue' in row, len(row)))
    if 'revenue' not in accounts:
        return None
    currency = seen['revenue'][0]
    if any(seen[key][0] != currency for key in accounts):
        raise DartError('FINANCIAL_CURRENCY_MISMATCH')
    return {'currency': currency, 'accounts': accounts}


def financial_hash(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def intact_financial_snapshot(snapshot):
    return snapshot.source_hash == financial_hash({
        'currency': snapshot.currency, 'accounts': snapshot.accounts,
    })


def collect_financial_snapshot(client, report, scope):
    if report.report_type != 'A001' or scope not in {'CFS', 'OFS'}:
        raise DartError('FINANCIAL_UNSUPPORTED_SCOPE')
    data = client.get('fnlttSinglAcntAll.json', {
        'corp_code': report.company.corp_code,
        'bsns_year': str(report.fiscal_year),
        'reprt_code': '11011',
        'fs_div': scope,
    })
    payload = annual_accounts(report, data)
    if payload is None:
        return None, False
    signature = financial_hash(payload)
    snapshot, created = CompanyFinancialSnapshot.objects.get_or_create(
        report=report, scope=scope, defaults={**payload, 'source_hash': signature},
    )
    if not created and snapshot.source_hash != signature:
        raise DartError('FINANCIAL_SOURCE_CHANGED_REVIEW_REQUIRED')
    return snapshot, created


def percent(value, base):
    return value * 100 / base


def rate_output(value):
    return str(value.quantize(Decimal('0.01'))) if value is not None else None


def string_or_null(value):
    return str(value) if value is not None else None


def financial_metrics(snapshot, as_of):
    report = snapshot.report
    revenue = snapshot.accounts['revenue']
    cost = snapshot.accounts.get('cost_of_sales', {})
    current = Decimal(revenue['current'])
    previous = Decimal(revenue['previous']) if revenue['previous'] is not None else None
    current_cost = Decimal(cost['current']) if cost else None
    previous_cost = Decimal(cost['previous']) if cost.get('previous') is not None else None
    earlier = BusinessReport.objects.filter(
        pk__in=selected_report_ids(as_of), company_id=report.company_id,
        report_type=report.report_type, fiscal_year=report.fiscal_year - 1,
    ).first()
    comparable = bool(earlier and (earlier.period_end.year, earlier.period_end.month) == (
        report.period_end.year - 1, report.period_end.month,
    ) and abs(earlier.period_end.day - report.period_end.day) <= 1)
    growth = (percent(current - previous, previous)
              if comparable and current >= 0 and previous is not None and previous > 0 else None)
    current_ratio = (percent(current_cost, current)
                     if current > 0 and current_cost is not None and current_cost >= 0 else None)
    previous_ratio = (percent(previous_cost, previous)
                      if comparable and previous is not None and previous > 0
                      and previous_cost is not None and previous_cost >= 0 else None)
    return {
        'scope': snapshot.scope, 'currency': snapshot.currency,
        'accounting_basis': 'audit_local_gaap' if report.report_type == 'AUDIT' else 'dart_statement',
        'revenue': str(current), 'previous_revenue': string_or_null(previous),
        'revenue_growth_percent': rate_output(growth),
        'cost_of_sales': string_or_null(current_cost),
        'cost_ratio_percent': rate_output(current_ratio),
        'previous_cost_ratio_percent': rate_output(previous_ratio),
        'cost_ratio_change_pp': rate_output(current_ratio - previous_ratio)
        if current_ratio is not None and previous_ratio is not None else None,
        'comparison_status': 'comparable' if comparable else 'period_unverified',
        'source': {'rcept_no': report.rcept_no, 'url': report.source_url,
                   'filed_at': report.filed_at.isoformat(), 'period_end': report.period_end.isoformat(),
                   'accounts': snapshot.accounts},
    }
