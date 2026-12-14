"""Read-only coverage evaluation, including unapproved drafts with explicit gates."""

import json

from django.core.management.base import BaseCommand

from benchmark.recommendations import date_window
from industry_radar.models import CaseObservation, CompanySnapshot
from industry_radar.review_audit import audit_observation, audit_snapshot, case_link_suggestions


class Command(BaseCommand):
    help = '과거 분석별 후속 관측의 시점·계획·승인 상태를 점검합니다. 추천·성공률 평가나 AI 호출이 아닙니다.'

    def handle(self, *args, **options):
        rows = []
        for snapshot in CompanySnapshot.objects.select_related('report__company').order_by('pk'):
            past = snapshot.report
            observations = CaseObservation.objects.filter(
                case__company_id=past.company_id, report__company_id=past.company_id,
                report__is_current=True, report__is_withdrawn=False,
                report__fiscal_year__gt=past.fiscal_year,
            ).select_related('case', 'report').order_by('report__fiscal_year', 'pk')
            later = []
            for observation in observations:
                window = date_window(observation.event_date)
                if observation.stage == 'planned':
                    timing = 'plan_only'
                elif window and window[1] <= past.period_end:
                    timing = 'historical_event_excluded'
                elif window and window[0] > past.period_end:
                    timing = 'dated_later_event_requires_review'
                else:
                    timing = 'event_timing_unknown'
                later.append({
                    'case_id': observation.case_id, 'observation_id': observation.pk,
                    'title': observation.case.title, 'year': observation.report.fiscal_year,
                    'source_url': observation.report.source_url, 'timing': timing,
                    'stage': observation.stage,
                    'findings': audit_observation(observation),
                    'review_status': observation.review_status,
                })
            rows.append({
                'snapshot_id': snapshot.pk, 'company': past.company.name,
                'past_year': past.fiscal_year, 'snapshot_findings': audit_snapshot(snapshot),
                'snapshot_approved': snapshot.is_active and snapshot.review_status == 'approved',
                'later_observations': later,
                'warning': '원문 표본의 관측 점검이며 유사도·추천 유용성·성과를 입증하지 않습니다.',
            })
        self.stdout.write(json.dumps({
            'read_only': True, 'ai_calls': 0, 'is_recommendation': False,
            'snapshots': rows, 'link_suggestions': case_link_suggestions(),
        }, ensure_ascii=False, indent=2))
