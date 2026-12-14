"""Public company reads. No external collection or AI calls on this path."""

from django.db.models import Exists, OuterRef, Prefetch

from industry_radar.models import BusinessReport, CompanySnapshot
from .models import Company


def annotated_reports():
    snapshots = CompanySnapshot.objects.filter(report_id=OuterRef('pk'))
    return BusinessReport.objects.annotate(
        public_ready=Exists(snapshots.filter(is_active=True, review_status='approved')),
        awaiting_review=Exists(snapshots.filter(
            review_status__in=['pending', 'review_required', 'machine_valid'],
        )),
    )


def company_queryset():
    reports = annotated_reports().filter(is_current=True, is_withdrawn=False)
    return Company.objects.prefetch_related(Prefetch(
        'businessreport_set', queryset=reports, to_attr='public_reports',
    )).order_by('name', 'corp_code')


def analysis_status(reports):
    if any(report.public_ready for report in reports):
        return 'ready'
    if any(report.awaiting_review for report in reports):
        return 'review_required'
    return 'data_pending' if reports else 'no_reports'
