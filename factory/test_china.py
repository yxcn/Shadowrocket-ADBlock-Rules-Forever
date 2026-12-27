"""ChinaMaxNoIP source, intersection and offline snapshot checks."""
import json
import unittest
from unittest.mock import Mock, patch

import requests

import china


SAMPLE = '\n'.join((*china.HEADER, '# DOMAIN: 1', '# TOTAL: 7', '.example.org', 'host.example.net', ''))
HEAD = '\n'.join((*china.HEADER, '# UPDATED: 2026-01-01', '# DOMAIN: 1', '# DOMAIN-KEYWORD: 3',
                  '# DOMAIN-SUFFIX: 2', '# USER-AGENT: 1', '# TOTAL: 7', ''))
RAW = HEAD + '.example.org\nhost.example.net\n'
PAIR = (HEAD + 'DOMAIN-SUFFIX,cn\nDOMAIN-KEYWORD,baidu\nDOMAIN-KEYWORD,alipay\n'
        'DOMAIN-KEYWORD,bilibili\nUSER-AGENT,ExampleApp*\n')
GEO = ('+.baidu.com\n+.baidu\n+.other.test\n+.cdn.baidu.com\n+.bilibili.tv\n+.alipay.com\n'
       '+.baidu.example.org\n+.a.alipay.com\n+.cn')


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
            get.return_value = Mock(status_code=200, content=body)
            return china.download_file(metadata, china.REPO, 'master', china.SOURCE)

        self.assertEqual(serve(meta, raw), SAMPLE)
        self.assertEqual(get.call_args.args[0], china.RAW_URL)
        for call in get.call_args_list:
            self.assertFalse(call.kwargs['allow_redirects'])
            self.assertIn('timeout', call.kwargs)
        for metadata, body in (({}, raw), (dict(meta, path='other'), raw), (meta, b''),
                               (meta, b'<html>error</html>'), (meta, raw[:-1]),
                               (meta, raw.replace(b'host', b'lost'))):
            with self.assertRaises(ValueError):
                serve(metadata, body)

    @patch('china.fetch')
    def test_same_directory_snapshot_and_independent_geosite_blob(self, fetch):
        def meta(path, text):
            return dict(type='file', path=path, sha=china.blob_id(text.encode()), size=len(text.encode()))

        def serve(body=PAIR, geo=GEO):
            directory, cn = Mock(), Mock()
            directory.json.return_value = [meta(china.SOURCE, RAW), meta(china.COMPANION, PAIR)]
            cn.json.return_value = meta(china.GEO_PATH, GEO)
            fetch.side_effect = [directory, Mock(content=RAW.encode()), Mock(content=body.encode()), cn,
                                 Mock(content=geo.encode())]

        serve()
        with patch('china.make_supplement', return_value='verified') as make:
            self.assertEqual(china.download(), (RAW, 'verified'))
            make.assert_called_once_with(RAW, PAIR, GEO)
        self.assertEqual([c.args[0] for c in fetch.call_args_list][::3], [china.METADATA_URL, china.GEO_METADATA])
        for body, geo in ((PAIR.replace('baidu', 'other'), GEO), (PAIR, GEO.replace('baidu', 'other'))):
            serve(body, geo)
            with self.assertRaisesRegex(ValueError, 'blob mismatch'):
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

    def test_companion_headers_and_totals(self):
        self.assertEqual(china.selectors(RAW, PAIR), ({'baidu', 'alipay', 'bilibili'}, {'cn'}))
        for bad in ('', '<html>\n', PAIR[:-1], PAIR.replace('2026-', '2025-'),
                    PAIR.replace('DOMAIN-SUFFIX,cn\n', ''), PAIR.replace('alipay', 'baidu'),
                    PAIR.replace('baidu', 'baidu,DIRECT'), PAIR.replace('baidu', '*'),
                    PAIR.replace('USER-AGENT,ExampleApp*', 'FINAL,PROXY')):
            with self.subTest(sample=bad[-35:]), self.assertRaises(ValueError):
                china.selectors(RAW, bad)
        for key in ['DOMAIN: 1', 'DOMAIN-SUFFIX: 2', 'DOMAIN-KEYWORD: 3', 'USER-AGENT: 1', 'TOTAL: 7']:
            with self.assertRaisesRegex(ValueError, 'count'):
                china.selectors(RAW.replace(key, key[:-1] + '9'), PAIR.replace(key, key[:-1] + '9'))

    def test_geosite_only_counts_unique_suffixes(self):
        geo = GEO + '\n+.baidu.com\n+.BAIDU.com\nbaidu-exact.test\nBAIDU-EXACT.test'
        count = len(GEO.splitlines())
        with patch('china.MIN_GEO', count):
            record = json.loads(china.make_supplement(RAW, PAIR, geo))
            self.assertEqual(record['geosite_blob'], china.blob_id(geo.encode()))
            self.assertEqual(record['geosite_count'], count)
            self.assertEqual(record['matches'], json.loads(china.make_supplement(RAW, PAIR, GEO))['matches'])
            self.assertNotIn('baidu-exact.test', record['matches'])
        with patch('china.MIN_GEO', count + 1), self.assertRaisesRegex(ValueError, 'incomplete'):
            china.make_supplement(RAW, PAIR, geo)

    @patch('china.MIN_GEO', 1)
    def test_geosite_rejects_invalid_records_even_above_floor(self):
        for row in ('', '<html>', '+.bad..test', 'keyword:baidu', '+.domain.net,DIRECT',
                    '+.127.0.0.1', '127.0.0.1', 'baidu', '.bad.org', '*.bad.org', 'bad.org,DIRECT',
                    'baidu..example', 'a' * 64 + '.org', 'baidu.com ', 'https://baidu.com'):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, 'GeoSite CN'):
                china.make_supplement(RAW, PAIR, GEO + '\n' + row + '\n')

    @patch('china.MIN_GEO', 1)
    def test_bounded_suffixes_and_earlier_rules(self):
        inputs = china.make_supplement(RAW, PAIR, GEO + '\n+.baidu-aws.test')
        pre = ('DOMAIN-SUFFIX,bilibili.tv,PROXY\nDOMAIN-SUFFIX,mobads.baidu.com,REJECT\n'
               'DOMAIN-KEYWORD,aws,PROXY\n'
               'DOMAIN-SET,https://example.test/cn,DIRECT\n')
        output = china.enhance(RAW, inputs, pre)
        self.assertEqual([s for s in output.splitlines() if not s.startswith('#')],
                         ['.example.org', 'host.example.net', '.alipay.com', '.baidu.com'])
        self.assertEqual(china.domain_count(output, enhanced=True), 4)
        self.assertNotIn('USER-AGENT', output)
        self.assertNotIn('DOMAIN-KEYWORD', output)
        record = json.loads(inputs)
        for matches in ([], ['baidu'], ['unrelated.test'], ['baidu.com', 'baidu.com']):
            with self.assertRaises(ValueError):
                china.enhance(RAW, json.dumps(dict(record, matches=matches)), pre)
        with self.assertRaisesRegex(ValueError, 'blob mismatch'):
            china.enhance(RAW.replace('host', 'lost'), inputs, pre)

    def test_offline_supplement_requires_its_own_blob(self):
        with patch('china.snapshot', return_value=RAW), patch('china.SUPPLEMENT') as src, \
                patch('china.SUPPLEMENT_BLOB') as blob:
            blob.read_text.return_value = china.blob_id(b'validated\n') + '\n'
            src.read_bytes.return_value = b'validated\n'
            self.assertEqual(china.inputs(False), (RAW, 'validated\n'))
            src.read_bytes.return_value = b'untrusted\n'
            with self.assertRaisesRegex(ValueError, 'blob mismatch'):
                china.inputs(False)


if __name__ == '__main__':
    unittest.main()
