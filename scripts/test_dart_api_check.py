"""Offline safety and extraction tests; no API key, network or DB required."""

import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import dart_api_check as dart


def archive(files):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as file:
        for name, content in files.items():
            file.writestr(name, content)
    return result.getvalue()


class ParsingTests(unittest.TestCase):
    def test_year_uses_report_title_not_receipt_date(self):
        self.assertEqual(dart.fiscal_year("[기재정정]사업보고서 (2023.12)"), 2023)
        self.assertIsNone(dart.fiscal_year("반기보고서 (2023.06)"))

    def test_entities_and_dtd_are_rejected(self):
        content = b'<!DOCTYPE x [<!ENTITY x SYSTEM "file:///secret">]><x>&x;</x>'
        for parse in (dart.parse_xml, dart.parse_report_xml):
            with self.assertRaises(dart.CheckError):
                parse(content)
            with self.assertRaises(dart.CheckError):
                parse(content.decode().encode("utf-16"))

    def test_zip_traversal_and_bounded_expansion(self):
        with self.assertRaises(dart.CheckError):
            list(dart.zip_members(archive({"../outside.xml": "x"})))
        with patch.object(dart, "MAX_UNPACKED", 2):
            with self.assertRaises(dart.CheckError):
                list(dart.zip_members(archive({"safe.xml": "123"})))

    def test_literal_angle_strings_and_ampersands_are_preserved(self):
        tree, quality = dart.parse_report_xml(
            '<DOCUMENT><P>R&D <신 설> 및 <램프 제품></P></DOCUMENT>'.encode()
        )
        self.assertEqual(dart.text_of(tree), "R&D <신 설> 및 <램프 제품>")
        self.assertEqual(quality["literal_angle_strings_escaped"], 2)
        self.assertFalse(quality["recovery_errors"])

    def test_business_scope_and_table_rows(self):
        xml = '''<DOCUMENT><DOCUMENT-NAME>사업보고서</DOCUMENT-NAME>
        <TITLE>II. 사업의 내용</TITLE><TITLE>2. 주요 제품 및 서비스</TITLE>
        <P>당사는 자동차 부품을 생산합니다.</P>
        <TABLE><TR><TH>제품</TH><TH>매출</TH></TR>
        <TR><TD>모터</TD><TD>10</TD></TR></TABLE>
        <TITLE>III. 재무에 관한 사항</TITLE><P>excluded</P></DOCUMENT>'''
        metadata = {"corp_code": "00000001", "year": 2023, "rcept_no": "20240301000001"}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(dart, "ROOT", root):
                result = dart.analyze_report(
                    archive({"main.xml": xml, "audit.xml": "<DOCUMENT><P>audit</P></DOCUMENT>"}),
                    metadata, root / "processed",
                )
                blocks = json.loads((root / result["output"] / "blocks.json").read_text("utf-8"))
            self.assertEqual(len(blocks), 2)
            self.assertNotIn("excluded", str(blocks))
            self.assertEqual(blocks[1]["rows"], [["제품", "매출"], ["모터", "10"]])

    def test_rate_limit_stops_without_logging_key(self):
        response = unittest.mock.MagicMock()
        response.status_code = 200
        response.iter_content.return_value = [b'{"status":"020"}']
        response.__enter__.return_value = response
        with tempfile.TemporaryDirectory() as directory:
            client = dart.Client("secret-do-not-print", Path(directory))
            with patch.object(client.session, "get", return_value=response):
                with self.assertRaisesRegex(dart.CheckError, "020_RATE_LIMIT_STOP"):
                    client.get("list.json", {"corp_code": "00000001"}, "list.json")
            self.assertNotIn("secret-do-not-print", json.dumps(client.events))

    def test_network_exception_does_not_expose_request_url(self):
        client = dart.Client("secret-do-not-print", Path("unused"))
        with patch.object(client.session, "get", side_effect=dart.requests.ConnectionError("url?crtfc_key=secret-do-not-print")):
            with patch.object(dart.time, "sleep"):
                with self.assertRaises(dart.CheckError) as caught:
                    client.get("company.json", {}, "unused.json")
        self.assertNotIn("secret-do-not-print", str(caught.exception))
        self.assertNotIn("secret-do-not-print", json.dumps(client.events))


if __name__ == "__main__":
    unittest.main()
