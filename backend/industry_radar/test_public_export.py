import gzip
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TransactionTestCase

from companies.models import Company
from .models import BusinessReport, CompanySnapshot, InsightPost


class PublicExportTests(TransactionTestCase):
    def test_export_omits_private_records_and_reviewer_without_changing_source(self):
        user = get_user_model().objects.create_user(
            username='private-export-user', password='not-for-production',
            email='private@example.test',
        )
        company = Company.objects.create(corp_code='00000001', name='Public company')
        report = BusinessReport.objects.create(
            company=company, fiscal_year=2025, period_end='2025-12-31',
            report_type='A001', rcept_no='20260101000001',
            filed_at='2026-01-01T00:00:00Z', raw_path='dart/public.zip',
            raw_sha256='a' * 64, source_url='https://example.test/disclosure',
        )
        snapshot = CompanySnapshot.objects.create(
            report=report, processing_key='a' * 64, review_status='approved',
            reviewed_by=user, is_active=True, embedding_dimensions=1536,
        )
        InsightPost.objects.create(author=user, title='Private post', body='Never export me')
        with TemporaryDirectory() as directory:
            output = Path(directory) / 'public.jsonl.gz'
            call_command('export_public_data', output=output, stdout=StringIO())
            with gzip.open(output, 'rt', encoding='utf-8') as stream:
                data = [json.loads(line) for line in stream if line.strip()]
        labels = {row['model'] for row in data}
        self.assertEqual(labels, {
            'companies.company', 'industry_radar.businessreport',
            'industry_radar.companysnapshot',
        })
        exported_snapshot = next(row for row in data if row['model'].endswith('.companysnapshot'))
        self.assertNotIn('reviewed_by', exported_snapshot['fields'])
        self.assertEqual(exported_snapshot['fields']['review_status'], 'approved')
        snapshot.refresh_from_db()
        self.assertEqual(snapshot.reviewed_by_id, user.pk)
        self.assertEqual(InsightPost.objects.count(), 1)
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_existing_export_is_preserved(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / 'public.jsonl.gz'
            output.write_bytes(b'existing archive')
            with self.assertRaises(CommandError):
                call_command('export_public_data', output=output, stdout=StringIO())
            self.assertEqual(output.read_bytes(), b'existing archive')

    def test_compressed_jsonl_loads_with_django_loaddata(self):
        company = Company.objects.create(corp_code='00000002', name='Round trip')
        original_pk = company.pk
        with TemporaryDirectory() as directory:
            output = Path(directory) / 'public.jsonl.gz'
            call_command('export_public_data', output=output, stdout=StringIO())
            # Only this synthetic test row is removed; this is an isolated test DB.
            company.delete()
            call_command('loaddata', str(output), stdout=StringIO())
        restored = Company.objects.get(pk=original_pk)
        self.assertEqual(restored.name, 'Round trip')
        self.assertEqual(restored.corp_code, '00000002')
