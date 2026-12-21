"""Export only public disclosure models, without member records or reviewer IDs."""

import gzip
from itertools import chain
import json
from pathlib import Path

from django.core import serializers
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from companies.models import Company
from industry_radar.models import (
    BusinessCase, BusinessReport, CaseObservation, CompanyEvidenceSnapshot,
    CompanyFinancialSnapshot, CompanySnapshot, DocumentChunk,
    ReportOperatingFact, RevenueSegment, RevenueStructure, SourceBlock,
)


PUBLIC_MODELS = (
    Company, BusinessReport, SourceBlock, CompanySnapshot, BusinessCase,
    CaseObservation, DocumentChunk, RevenueStructure, RevenueSegment,
    CompanyEvidenceSnapshot, CompanyFinancialSnapshot, ReportOperatingFact,
)


class Command(BaseCommand):
    help = (
        'Export public companies/disclosures to a new .jsonl.gz; '
        'exclude members and reviewer IDs.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--output', type=Path, required=True)

    def handle(self, *args, **options):
        output = options['output']
        if not output.name.endswith('.jsonl.gz'):
            raise CommandError('Use a new .jsonl.gz output path.')
        public_labels = {model._meta.label_lower for model in PUBLIC_MODELS}
        allowed_fields = set()
        excluded_fields = set()
        for model in PUBLIC_MODELS:
            for field in model._meta.local_fields:
                if (field.is_relation
                        and field.related_model._meta.label_lower not in public_labels):
                    if not field.null:
                        raise CommandError('Public export has a required private relationship.')
                    excluded_fields.add(field.name)
                else:
                    allowed_fields.add(field.name)
        allowed_fields -= excluded_fields

        output.parent.mkdir(parents=True, exist_ok=True)
        try:
            destination = output.open('xb')
        except FileExistsError:
            raise CommandError('Output exists; existing exports are never overwritten.') from None
        try:
            with destination, transaction.atomic():
                if connection.vendor == 'postgresql':
                    with connection.cursor() as cursor:
                        cursor.execute(
                            'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'
                        )
                counts = {model._meta.label_lower: model.objects.count()
                          for model in PUBLIC_MODELS}
                records = chain.from_iterable(
                    model.objects.order_by('pk').iterator(chunk_size=200)
                    for model in PUBLIC_MODELS
                )
                with gzip.open(destination, 'wt', encoding='utf-8') as compressed:
                    serializers.serialize(
                        'jsonl', records, fields=sorted(allowed_fields),
                        stream=compressed, ensure_ascii=False,
                    )
        except BaseException:
            destination.close()
            output.unlink()
            raise
        self.stdout.write(json.dumps({
            'counts': counts, 'private_models_exported': 0,
            'excluded_fields': sorted(excluded_fields),
        }, ensure_ascii=False))
