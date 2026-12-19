"""ChinaMaxNoIP is a domain list, not a list of rules with policies."""
import unittest
from unittest.mock import Mock, patch

import requests

import china


SAMPLE = '\n'.join((*china.HEADER, '# DOMAIN: 1', '# TOTAL: 7', '.example.org', 'host.example.net', ''))


class ChinaTests(unittest.TestCase):
    def test_count_only_records_and_preserve_leading_dots(self):
        self.assertEqual(china.domain_count(SAMPLE), 2)
        self.assertEqual(china.domain_count(SAMPLE + '.xn--xample-9ua.org\n'), 3)
        self.assertEqual(china.blob_id(b'hello\n'), 'ce013625030ba8dba906f756967f9e9ca394464a')

    def test_bad_domain_sets(self):
        for bad in ('', '<html>not found</html>\n', SAMPLE[:-1], SAMPLE.replace('blackmatrix7', 'unknown'),
                    SAMPLE.replace('# DOMAIN: 1', '# DOMAIN: 2'),
                    SAMPLE.replace('.example.org\n', ''), SAMPLE.replace('host.example.net\n', '')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                china.domain_count(bad)
        for row in ('', '.EXAMPLE.org', 'host.example.net', '1.2.3.4', '::1', 'intranet',
                    'a..org', '..example.org', '-a.net', 'b-.org', 'a' * 64 + '.org',
                    'test.org,DIRECT', 'DOMAIN-SUFFIX,example.com', 'a.org\x00', ' a.com',
                    '[Rule]', 'https://example.com', '# unexpected footer', '*.test.org'):
            with self.subTest(row=row), self.assertRaises(ValueError):
                china.domain_count(SAMPLE + row + '\n')

    @patch('scanner.requests.get')
    def test_download_requires_matching_upstream_blob(self, get):
        raw = SAMPLE.encode()
        meta = dict(type='file', path=china.SOURCE, sha=china.blob_id(raw), size=len(raw))

        def serve(metadata, body):
            head = Mock(status_code=200)
            head.json.return_value = metadata
            get.side_effect = [head, Mock(status_code=200, content=body)]

        serve(meta, raw)
        self.assertEqual(china.download(), SAMPLE)
        self.assertEqual([call.args[0] for call in get.call_args_list], [china.METADATA_URL, china.RAW_URL])
        for call in get.call_args_list:
            self.assertFalse(call.kwargs['allow_redirects'])
            self.assertIn('timeout', call.kwargs)
        for metadata, body in (({}, raw), (dict(meta, path='other'), raw), (meta, b''),
                               (meta, b'<html>error</html>'), (meta, raw[:-1]),
                               (meta, raw.replace(b'host', b'lost'))):
            serve(metadata, body)
            with self.assertRaises(ValueError):
                china.download()

    @patch('scanner.time.sleep')
    @patch('scanner.requests.get')
    def test_http_failure_is_bounded(self, get, sleep):
        for status in (302, 404, 503):
            get.reset_mock()
            sleep.reset_mock()
            get.return_value = Mock(status_code=status)
            with self.assertRaises(SystemExit):
                china.download()
            self.assertEqual(get.call_count, 5)
            self.assertEqual(sleep.call_count, 4)
        get.side_effect = requests.Timeout()
        with self.assertRaises(requests.Timeout):
            china.download()

    def test_offline_snapshot_checks_git_id(self):
        with patch('china.LIST') as source, patch('china.BLOB') as blob:
            blob.read_text.return_value = china.blob_id(SAMPLE.encode()) + '\n'
            source.read_bytes.return_value = SAMPLE.encode()
            self.assertEqual(china.snapshot(), SAMPLE)
            source.read_bytes.return_value = SAMPLE.replace('host', 'lost').encode()
            with self.assertRaisesRegex(ValueError, 'blob mismatch'):
                china.snapshot()


if __name__ == '__main__':
    unittest.main()
