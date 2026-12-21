"""Direct, source-backed comparison of two public DART companies."""

from decimal import Decimal
import hashlib

from industry_radar.financials import financial_metrics, intact_financial_snapshot
from industry_radar.models import (
    BusinessReport, CaseObservation, CompanyFinancialSnapshot, CompanySnapshot,
    RevenueStructure, SourceBlock,
)
from industry_radar.operating_facts import report_operations
from industry_radar.parsing import PARSER_VERSION
from industry_radar.report_selection import business_overview, selected_report_ids
from industry_radar.revenue import structure_output, valid_structure
from .recommendations import STAGES, citations_for, cosine, date_window


def business_similarity(left, right):
    if (not left or not right or left.embedding is None or right.embedding is None
            or not left.embedding_model or left.embedding_model != right.embedding_model
            or left.embedding_dimensions != 1536 or right.embedding_dimensions != 1536):
        return {'status': 'unavailable', 'score': None}
    for snapshot in (left, right):
        if hashlib.sha256(snapshot.feature_text.encode()).hexdigest() != snapshot.embedding_input_hash:
            return {'status': 'unavailable', 'score': None}
    try:
        score = cosine(left.embedding, right.embedding)
    except (ValueError, TypeError, OverflowError):
        return {'status': 'unavailable', 'score': None}
    return {'status': 'ready', 'score': round(score, 6),
            'basis': 'approved_business_cosine', 'embedding_model': left.embedding_model}


def financial_difference(left, right):
    if not left or not right:
        return {'status': 'data_pending', 'deltas': None}
    if left['scope'] != right['scope']:
        return {'status': 'scope_mismatch', 'deltas': None}
    if left.get('accounting_basis') != right.get('accounting_basis'):
        return {'status': 'accounting_basis_mismatch', 'deltas': None}
    if left['currency'] != right['currency']:
        return {'status': 'currency_mismatch', 'deltas': None}
    if (left['source']['period_end'] != right['source']['period_end']
            or any(item['comparison_status'] != 'comparable' for item in (left, right))):
        return {'status': 'period_unverified', 'deltas': None}

    deltas = {}
    for key in ('revenue', 'revenue_growth_percent', 'cost_of_sales', 'cost_ratio_percent'):
        deltas[key] = (str(Decimal(left[key]) - Decimal(right[key]))
                       if left[key] is not None and right[key] is not None else None)
    return {'status': 'comparable', 'deltas': deltas}


def change_history(company, reports, year, as_of):
    if year is None:
        return [], []
    years = list(range(year - 4, year + 1))
    report_by_year = {report.fiscal_year: report for report in reports if report.fiscal_year in years}
    observations = CaseObservation.objects.filter(
        report__in=report_by_year.values(), case__company=company,
        review_status='approved', case__review_status='approved', case__is_active=True,
    ).select_related('case', 'report').order_by('-report__fiscal_year', '-report__filed_at', 'pk')
    changes = []
    observed_years = set()
    for observation in observations:
        stage = observation.stage if observation.stage in STAGES else 'unknown'
        event_window = date_window(observation.event_date)
        if event_window and event_window[0] > as_of and stage not in {'planned', 'research', 'development', 'unknown'}:
            continue
        citations = citations_for(observation)
        if not citations:
            continue
        observed_years.add(observation.report.fiscal_year)
        if len(changes) < 20:
            changes.append({
                'observation_id': observation.pk, 'case_id': observation.case_id,
                'company_id': company.pk, 'title': observation.case.title,
                'expansion_business': observation.case.expansion_business,
                'summary': observation.summary, 'stage': stage,
                'fiscal_year': observation.report.fiscal_year,
                'event_date': observation.event_date if event_window and stage != 'planned' else None,
                'source_url': observation.report.source_url, 'citations': citations,
            })
    coverage = [{
        'year': item, 'source_url': report_by_year[item].source_url if item in report_by_year else None,
        'status': ('reviewed_change' if item in observed_years else
                   'report_only' if item in report_by_year else 'no_report'),
    } for item in years]
    return coverage, changes


def panel(company, reports, report, metrics, year, as_of):
    overview, operations, revenues = None, [], []
    if report:
        paragraphs = SourceBlock.objects.filter(
            report=report, parser_version=report.active_parser_version or PARSER_VERSION,
            kind='paragraph', review_state='ready',
        ).order_by('order')
        overview = business_overview(report, paragraphs)
        operations = report_operations(report)
        approved = RevenueStructure.objects.filter(
            report=report, review_status='approved', period_kind='annual',
        ).select_related('report').prefetch_related('segments__case').order_by('accounting_scope', 'pk')
        revenues = [structure_output(row) for row in approved if valid_structure(row)]
    coverage, changes = change_history(company, reports, year, as_of)
    return {
        'id': company.pk, 'name': company.name, 'stock_code': company.stock_code,
        'corp_code': company.corp_code, 'industry_code': company.industry_code,
        'industry_category': company.industry_category,
        'report': {'year': report.fiscal_year, 'rcept_no': report.rcept_no,
                   'source_url': report.source_url} if report else None,
        'overview': overview, 'financial_metrics': metrics, 'operations': operations,
        'revenue_structures': revenues, 'coverage': coverage, 'changes': changes,
    }


def compare_companies(company, peer, year, scope, as_of):
    reports = list(BusinessReport.objects.filter(
        pk__in=selected_report_ids(as_of), company_id__in=(company.pk, peer.pk), report_type__in=['A001', 'AUDIT'],
    ).order_by('-fiscal_year', '-pk'))
    primary_reports = {report.fiscal_year: report for report in reports if report.company_id == company.pk}
    peer_reports = {report.fiscal_year: report for report in reports if report.company_id == peer.pk}
    shared_years = sorted(primary_reports.keys() & peer_reports.keys(), reverse=True)
    available_years = sorted(primary_reports.keys() | peer_reports.keys(), reverse=True)
    if year is None and shared_years:
        year = shared_years[0]
    primary_report, peer_report = primary_reports.get(year), peer_reports.get(year)
    chosen = [report for report in (primary_report, peer_report) if report]
    financials = [row for row in CompanyFinancialSnapshot.objects.filter(
        report__in=chosen,
    ).select_related('report').order_by('scope') if intact_financial_snapshot(row)]
    primary_scopes = {row.scope: row for row in financials if primary_report and row.report_id == primary_report.pk}
    peer_scopes = {row.scope: row for row in financials if peer_report and row.report_id == peer_report.pk}
    common_scopes = sorted(primary_scopes.keys() & peer_scopes.keys())
    selected_scope = scope or (common_scopes[0] if common_scopes else None)
    primary_financial = (primary_scopes.get(selected_scope) if selected_scope
                         else next(iter(primary_scopes.values()), None))
    peer_financial = (peer_scopes.get(selected_scope) if selected_scope
                      else next(iter(peer_scopes.values()), None))
    left = financial_metrics(primary_financial, as_of) if primary_financial else None
    right = financial_metrics(peer_financial, as_of) if peer_financial else None
    snapshots = {snap.report_id: snap for snap in CompanySnapshot.objects.filter(
        report__in=chosen, review_status='approved', is_active=True,
    )}
    similarity = business_similarity(
        snapshots.get(primary_report.pk) if primary_report else None,
        snapshots.get(peer_report.pk) if peer_report else None,
    )
    industry_status = ('code_match' if company.industry_code == peer.industry_code else 'code_differs') if (
        company.industry_code and peer.industry_code
    ) else 'unavailable'
    return {
        'as_of': as_of.isoformat(), 'fiscal_year': year, 'available_years': available_years,
        'shared_years': shared_years, 'scope': selected_scope, 'available_scopes': common_scopes,
        'industry_status': industry_status, 'business_similarity': similarity,
        'financial_comparison': financial_difference(left, right),
        'company': panel(company, primary_reports.values(), primary_report, left, year, as_of),
        'peer': panel(peer, peer_reports.values(), peer_report, right, year, as_of),
    }
