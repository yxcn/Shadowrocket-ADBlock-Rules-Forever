"""Offline negative tests for the generated profiles, rule sets and Pages gate."""
import unittest
from unittest.mock import Mock, patch

import requests

from publications import (CHINA, PROFILE, RULES, SETS, SPLIT, check_release, check_size,
                          reference, sections, set_rows)
from verify_pages import check_url, verify_pages


class PublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full = PROFILE.read_text(encoding='utf-8')
        cls.split = SPLIT.read_text(encoding='utf-8')
        cls.files = {path: path.read_text(encoding='utf-8') for path in SETS}

    def test_invalid_profiles(self):
        header = self.split.partition('[Rule]')[0]
        for bad in ('', '<html>not found</html>', header, header + '[Rule]\n',
                    self.split.replace('[Rule]', '[Rule]\n[Rule]'),
                    self.split.replace('AI = select', 'AI = fallback'),
                    self.split.replace('dns-direct-system = false', 'dns-direct-system = '),
                    self.split.replace('[General]', '[General]\nupdate-url = https://example.org'),
                    self.split.replace('FINAL,proxy', 'FINAL,DIRECT'),
                    self.split.replace(CHINA, 'DOMAIN-SET,https://example.org/test,DIRECT')):
            with self.subTest(size=len(bad)), self.assertRaises(ValueError):
                sections(bad)

    def test_size_limit_and_regression(self):
        check_size('baseline', 800, 100, 1000)
        for value in ((799, 100, 1000), (99, 100, 0), (0, 1, 1)):
            with self.assertRaises(ValueError):
                check_size('broken', *value)

    def test_empty_or_malformed_list(self):
        path = RULES / 'ad-ip.list'
        for invalid in ('', '<html></html>\n', 'IP-CIDR,192.0.2.1/32',
                        'IP-CIDR,192.0.2.1/32,DIRECT\n', 'IP-CIDR,192.0.2.1/48\n',
                        'DOMAIN-SUFFIX,example.org\n', 'IP-CIDR,192.0.2.1/32\n' * 2):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                set_rows(path, invalid)

    def test_truncated_list_aborts_before_replacing_files(self):
        from build_confs import build
        files = self.files.copy()
        path = RULES / 'gfw-proxy.list'
        rows = files[path].splitlines(keepends=True)
        files[path] = ''.join(rows[:len(rows) * 7 // 10])
        with patch('build_confs.render_release', return_value=(self.full, self.split, files)), \
                patch('build_confs.tempfile.NamedTemporaryFile') as write:
            with self.assertRaisesRegex(ValueError, 'gfw-proxy.list'):
                build('test')
            write.assert_not_called()

    def test_order_policy_and_content(self):
        direct, proxy = map(reference, (RULES / 'gfw-direct.list', RULES / 'gfw-proxy.list'))
        for invalid in (self.split.replace(direct, ''), self.split.replace(direct, direct + '\n' + direct),
                        self.split.replace(direct + '\n' + proxy, proxy + '\n' + direct),
                        self.split.replace(direct, direct.replace(',DIRECT', ',PROXY')),
                        self.split.replace('tiktokcdn.com,PROXY', 'tiktokcdn.com,DIRECT')):
            with self.assertRaises(ValueError):
                check_release(self.full, invalid, self.files)
        mismatch = self.files.copy()
        path = RULES / 'gfw-proxy.list'
        mismatch[path] = ''.join(reversed(mismatch[path].splitlines(keepends=True)))
        with self.assertRaisesRegex(ValueError, 'first-match order'):
            check_release(self.full, self.split, mismatch)

    def test_local_survival_rules(self):
        rules = sections(self.split)['[Rule]']
        first_ad = rules.index(reference(RULES / 'ad-domains.list'))
        for host in ('tiktokv.com', 'tiktokv.eu', 'tiktokv.us', 'tiktok.com',
                     'tiktokcdn.com', 'tiktokcdn-us.com', 'tiktokcdn-eu.com'):
            self.assertGreater(rules.index(f'DOMAIN-SUFFIX,{host},PROXY'), first_ad)
        for domain in ('chatgpt.com', 'openai.com', 'claude.ai'):
            self.assertLess(rules.index(f'DOMAIN-SUFFIX,{domain},AI'), first_ad)

    @patch('verify_pages.requests.get')
    def test_public_response_must_be_exact(self, get):
        for status, content in ((200, b''), (200, b'<html>error</html>'), (200, b'old version'),
                                (301, SPLIT.read_bytes()), (404, b'')):
            get.return_value = Mock(status_code=status, content=content)
            with self.assertRaises(ValueError):
                check_url(SPLIT)
        get.return_value = Mock(status_code=200, content=SPLIT.read_bytes())
        with patch('builtins.print'):
            check_url(SPLIT)
        self.assertFalse(get.call_args.kwargs['allow_redirects'])

    @patch('verify_pages.verify')
    @patch('verify_pages.check_url')
    @patch('verify_pages.time.sleep')
    def test_retry_is_bounded_and_rechecks_release(self, sleep, check, verify):
        check.side_effect = [None, requests.Timeout(), *([None] * 8)]
        with patch('builtins.print'):
            verify_pages(60)
        self.assertEqual(check.call_count, 10)
        sleep.assert_called_once()
        check.side_effect = ValueError('old')
        with self.assertRaises(ValueError):
            verify_pages(0)


if __name__ == '__main__':
    unittest.main()
