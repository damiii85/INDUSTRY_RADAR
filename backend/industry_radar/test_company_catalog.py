from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile

from django.core.management import call_command
from django.test import TestCase

from companies.models import Company
from .management.commands.collect_company_catalog import catalog_rows
from .services import DartError


def catalog_archive(xml):
    output = BytesIO()
    with zipfile.ZipFile(output, 'w') as archive:
        archive.writestr('CORPCODE.xml', xml)
    return output.getvalue()


class CompanyCatalogTests(TestCase):
    def test_import_adds_catalog_companies_without_overwriting_existing_corpus(self):
        Company.objects.create(corp_code='00000001', name='이미 수집된 기업', industry_code='261')
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'corpCode.zip'
            path.write_bytes(catalog_archive('''<result>
                <list><corp_code>00000001</corp_code><corp_name>원장 이름</corp_name>
                  <stock_code>123456</stock_code><modify_date>20261219</modify_date></list>
                <list><corp_code>00000002</corp_code><corp_name>새 법인</corp_name>
                  <stock_code></stock_code><modify_date>20261220</modify_date></list>
            </result>'''))
            call_command('collect_company_catalog', archive=path, stdout=StringIO())
            self.assertEqual(Company.objects.count(), 1)
            for _ in range(2):
                call_command('collect_company_catalog', archive=path, apply=True, stdout=StringIO())
        existing = Company.objects.get(corp_code='00000001')
        self.assertEqual(existing.name, '이미 수집된 기업')
        self.assertEqual(existing.industry_code, '261')
        self.assertEqual(Company.objects.count(), 2)

    def test_catalog_rejects_a_document_type(self):
        with self.assertRaisesMessage(DartError, 'DART_UNSAFE_COMPANY_XML'):
            catalog_rows(catalog_archive('<!DOCTYPE result><result/>'))
