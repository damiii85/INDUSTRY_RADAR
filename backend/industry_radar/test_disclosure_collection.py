import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
import zipfile

from django.test import SimpleTestCase, override_settings

from .disclosure_collection import collect_bundle
from .services import DartError


class DisclosureBundleTests(SimpleTestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        override = override_settings(BASE_DIR=Path(self.directory.name) / 'backend')
        override.enable()
        self.addCleanup(override.disable)
        self.client = Mock()
        self.receipt = '20251114002729'
        self.client.disclosure_inventory.return_value = [{
            'corp_code': '00164788', 'rcept_no': self.receipt,
            'report_nm': '분기보고서 (2025.09)', 'rcept_dt': '20251114',
        }]
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w') as archive:
            archive.writestr('report.xml', '<DOCUMENT/>')
        self.zip = output.getvalue()
        self.client.get.return_value = self.zip

    def collect(self, receipts=None, kinds=None):
        return collect_bundle(self.client, '00164788', '20250101', '20251231',
                              [self.receipt] if receipts is None else receipts, kinds or [])

    def test_download_is_idempotent_and_never_infers_correction_link(self):
        first, second = self.collect(), self.collect()
        self.assertEqual(first['manifest']['sha256'], second['manifest']['sha256'])
        self.assertIsNone(first['documents'][0]['supersedes_receipt'])
        self.assertFalse(first['saved_to_db'])
        path = Path(self.directory.name) / first['documents'][0]['path']
        self.assertEqual(path.read_bytes(), self.zip)

    def test_receipt_outside_company_inventory_is_rejected_before_download(self):
        with self.assertRaisesMessage(DartError, 'DART_RECEIPT_OUTSIDE_INVENTORY'):
            self.collect(['20251114002730'])
        self.client.get.assert_not_called()

    def test_changed_stored_source_is_preserved_and_reported(self):
        first = self.collect()
        path = Path(self.directory.name) / first['documents'][0]['path']
        path.write_bytes(b'previous source differs')
        second = self.collect()
        self.assertEqual(second['errors'][0]['code'], 'DART_STAGED_SOURCE_CHANGED')
        self.assertEqual(path.read_bytes(), b'previous source differs')

    def test_structured_no_data_is_not_a_failure_or_business_success(self):
        self.client.get.return_value = {'status': '013', 'message': '조회된 데이터 없음'}
        result = self.collect([], ['business_transfer'])
        self.assertEqual(result['structured'][0]['count'], 0)
        self.assertEqual(result['errors'], [])

    def test_foreign_structured_company_is_not_saved_as_matching_event(self):
        self.client.get.return_value = {'status': '000', 'list': [{'corp_code': '00123456'}]}
        result = self.collect([], ['business_transfer'])
        self.assertEqual(result['structured'], [])
        self.assertEqual(result['errors'][0]['code'], 'DART_REPORT_COMPANY_MISMATCH')
