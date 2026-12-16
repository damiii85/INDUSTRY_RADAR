import io
import zipfile

from django.test import SimpleTestCase

from .parsing import extract_blocks, legacy_xml_bytes
from .services import DartError


XML = '''<?xml version="1.0" encoding="utf-8"?>
<DOCUMENT><DOCUMENT-NAME>사업보고서</DOCUMENT-NAME><BODY>
<TITLE>II. 사업의 내용</TITLE>
<TITLE>1. 사업의 개요</TITLE>
<P>정밀 베어링을 생산합니다.</P>
<TITLE>2. 주요 제품 및 서비스</TITLE>
<P>주요 제품은 베어링입니다.</P>
</BODY></DOCUMENT>'''


def archive_bytes(content):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as archive:
        archive.writestr('report.xml', content)
    return output.getvalue()


class LegacyEncodingTests(SimpleTestCase):
    def test_mislabeled_cp949_has_exact_text_and_explicit_provenance(self):
        content = archive_bytes(XML.encode('cp949'))
        with self.assertRaisesMessage(DartError, 'PARSER_UNSUPPORTED_ENCODING'):
            extract_blocks(content)
        blocks = extract_blocks(content, legacy_encoding=True)
        self.assertEqual([b['text'] for b in blocks],
                         ['정밀 베어링을 생산합니다.', '주요 제품은 베어링입니다.'])
        self.assertEqual(blocks[0]['source_locator']['parsing']['source_encoding'], 'cp949')
        self.assertEqual(blocks[0]['source_locator']['line'], 5)

    def test_utf8_existing_default_output_is_unchanged(self):
        content = archive_bytes(XML.encode('utf-8'))
        old = extract_blocks(content)
        new = extract_blocks(content, legacy_encoding=True)
        self.assertEqual([b['text'] for b in old], [b['text'] for b in new])
        self.assertNotIn('source_encoding', old[0]['source_locator']['parsing'])

    def test_invalid_bytes_are_never_replaced_or_dropped(self):
        with self.assertRaisesMessage(DartError, 'PARSER_UNSUPPORTED_ENCODING'):
            legacy_xml_bytes(b'<?xml?><P>\xff</P>')

    def test_legacy_mode_still_rejects_entities(self):
        content = XML.replace('<DOCUMENT>', '<!DOCTYPE DOCUMENT [<!ENTITY x SYSTEM "file:///secret">]><DOCUMENT>')
        with self.assertRaisesMessage(DartError, 'PARSER_DTD_OR_ENTITY_REJECTED'):
            extract_blocks(archive_bytes(content.encode('cp949')), legacy_encoding=True)
