import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import hashlib

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from .management.commands.collect_reviewed_sample import intact_source


class ReviewedSampleTests(SimpleTestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / 'sources.json'
        self.expected = dict(corp_code='12345678', year=2023,
                             receipt='20240321000001', raw_sha256='0' * 64)
        self.plan = dict(version='reviewed-sources-v1', as_of='20261217',
                         reports=[self.expected])
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.plan), encoding='utf-8')

    def test_default_plan_does_not_collect_or_access_database(self):
        output = io.StringIO()
        with patch('industry_radar.management.commands.collect_reviewed_sample.call_command') as collect:
            call_command('collect_reviewed_sample', sources=str(self.path), stdout=output)
        collect.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['reports'], 1)

    def test_duplicate_logical_reports_are_rejected_before_collection(self):
        self.plan['reports'] *= 2
        self.save()
        with self.assertRaisesMessage(CommandError, 'SAMPLE_INVALID_SOURCE_PLAN'):
            call_command('collect_reviewed_sample', sources=str(self.path), collect=True)

    def test_missing_local_source_uses_frozen_cutoff_and_checks_hash(self):
        raw = self.root / 'data/raw/source.zip'
        raw.parent.mkdir(parents=True)
        raw.write_bytes(b'public source')
        self.expected['raw_sha256'] = hashlib.sha256(raw.read_bytes()).hexdigest()
        self.save()
        report = SimpleNamespace(raw_path='source.zip',
                                 rcept_no=self.expected['receipt'],
                                 raw_sha256=self.expected['raw_sha256'])
        module = 'industry_radar.management.commands.collect_reviewed_sample.'
        with override_settings(BASE_DIR=self.root / 'backend'):
            with patch(module + 'BusinessReport') as model, \
                    patch(module + 'call_command') as collect, \
                    patch(module + 'parse_report', return_value=([{}], True)) as parse:
                model.objects.filter.return_value.first.return_value = None
                model.objects.get.return_value = report
                call_command('collect_reviewed_sample', sources=str(self.path),
                             collect=True, stdout=io.StringIO())
        self.assertEqual(collect.call_args.kwargs['end'], '20261217')
        self.assertEqual(collect.call_args.kwargs['corp_code'], '12345678')
        parse.assert_called_once_with(report.rcept_no)

    def test_raw_path_cannot_escape_local_source_directory(self):
        report = SimpleNamespace(raw_path='../../private',
                                 rcept_no=self.expected['receipt'], raw_sha256='0' * 64)
        with override_settings(BASE_DIR=self.root / 'backend'):
            self.assertFalse(intact_source(report, self.expected))
