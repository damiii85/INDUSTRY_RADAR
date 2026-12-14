"""Emit a safe, read-only review checklist."""

import json

from django.core.management.base import BaseCommand

from industry_radar.review_audit import dataset_audit


class Command(BaseCommand):
    help = '분석 원문 무결성과 사례의 주체·계획·철수 검토 항목을 출력합니다. DB 변경·AI 호출 없음.'

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(dataset_audit(), ensure_ascii=False, indent=2))
