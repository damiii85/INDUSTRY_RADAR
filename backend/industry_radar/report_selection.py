"""Public report versions at a cutoff, including withdrawal semantics."""

from django.db.models import BooleanField, Case, Exists, OuterRef, Q, Value, When

from .models import BusinessReport


def selected_report_ids(as_of):
    reports = BusinessReport.objects.filter(filed_at__date__lte=as_of)
    later = reports.filter(
        company_id=OuterRef('company_id'), fiscal_year=OuterRef('fiscal_year'),
        report_type=OuterRef('report_type'),
    ).filter(
        Q(filed_at__gt=OuterRef('filed_at'))
        | Q(filed_at=OuterRef('filed_at'), rcept_no__gt=OuterRef('rcept_no'))
        | Q(filed_at=OuterRef('filed_at'), rcept_no=OuterRef('rcept_no'), pk__gt=OuterRef('pk')),
    )
    return reports.annotate(_selected=Case(
        When(is_withdrawn=True, then=Value(False)), default=~Exists(later),
        output_field=BooleanField(),
    )).filter(_selected=True).values('pk')
