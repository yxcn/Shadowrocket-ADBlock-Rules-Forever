"""Offline negative tests for the generated profiles, rule sets and Pages gate."""
import json
import unittest
from unittest.mock import Mock, call, patch

import requests

import china
from publications import (BASE_URL, BUILD_FILES, CHINA, LEGACY_CHINA, PROFILE, RULES, RULE_FILES, SPLIT,
                          check_release, check_size, reference, sections, set_rows)
from verify_pages import PUBLIC_FILES, check_url, verify_pages


class PublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full = PROFILE.read_text(encoding='utf-8')
        cls.split = SPLIT.read_text(encoding='utf-8')
        cls.files = {path: path.read_text(encoding='utf-8') for path in BUILD_FILES}

    def test_shared_domain_set(self):
        self.assertEqual(len(RULE_FILES), 5)
        self.assertEqual(CHINA, f'DOMAIN-SET,{BASE_URL}rules/china-max-no-ip-plus.list,DIRECT')
        self.assertNotIn(china.LIST, RULE_FILES)
        for profile in (self.full, self.split):
            self.assertNotIn(china.RAW_URL, profile)
            self.assertEqual(sections(profile)['[Rule]'].count(CHINA), 1)
            for bad in (LEGACY_CHINA, CHINA.replace('DIRECT', 'PROXY'), CHINA.replace('DOMAIN-SET', 'RULE-SET'),
                        f'DOMAIN-SET,{china.RAW_URL},DIRECT', CHINA + '\n' + CHINA):
                with self.assertRaises(ValueError):
                    sections(profile.replace(CHINA, bad))
        incomplete = self.files.copy()
        del incomplete[china.LIST]
        with self.assertRaisesRegex(ValueError, 'china-max-no-ip.list'):
            check_release(self.full, self.split, incomplete)

    def test_bad_china_download_leaves_all_outputs_untouched(self):
        from build_confs import build
        china_text = self.files[china.LIST]
        short = ''.join(row for row in china_text.splitlines(keepends=True) if not row.startswith('.'))
        short += '.short.test\n'
        self.assertLess(china.domain_count(short), 100000)
        with patch('build_confs.tempfile.NamedTemporaryFile') as write:
            for bad in ('', '<html></html>\n', short, china_text + 'FINAL,DIRECT\n'):
                with patch('china.download', return_value=(bad, self.files[china.SUPPLEMENT])), \
                        self.assertRaises(ValueError):
                    build('test', refresh_china=True)
            audit = json.loads(self.files[china.SUPPLEMENT])
            for key, value in [('geosite_count', 150), ('matches', audit['matches'][:15]),
                               ('companion', audit['companion'][:-1]), ('matches', ['unrelated.test'])]:
                injected = json.dumps(dict(audit, **{key: value}))
                with patch('china.download', return_value=(china_text, injected)), self.assertRaises(ValueError):
                    build('test', refresh_china=True)
            with patch('china.download', side_effect=requests.Timeout()), self.assertRaises(requests.Timeout):
                build('test', refresh_china=True)
            write.assert_not_called()

    def test_enhancement_preserves_upstream_and_boundaries(self):
        raw = self.files[china.LIST]
        extra = self.files[china.PLUS]
        original = [x for x in raw.splitlines() if not x.startswith('#')]
        rows = [x for x in extra.splitlines() if not x.startswith('#')]
        self.assertEqual(rows[:len(original)], original)
        added = rows[len(original):]
        self.assertTrue(all(x.startswith('.') and '.' in x[1:] for x in added))
        self.assertFalse({'.stripe.com', '.officecdn.microsoft.com', '.bilibili.tv', '.baidu.jp'} & set(added))
        for bad in (extra.replace('.baidu.com\n', '.baidu.example.org\n'), extra + '.unrelated.test\n'):
            with self.assertRaises(ValueError):
                check_release(self.full, self.split, {**self.files, china.PLUS: bad})

    def test_first_match_regressions(self):
        for line in ('DOMAIN-KEYWORD,baidu,DIRECT', 'DOMAIN-SUFFIX,baidu.com,PROXY',
                     'DOMAIN,chatgpt.com,PROXY', 'DOMAIN,ads.tiktok.com,PROXY',
                     'DOMAIN-KEYWORD,stripe,DIRECT', 'DOMAIN-SUFFIX,bilibili.tv,DIRECT'):
            with self.subTest(rule=line), self.assertRaises(ValueError):
                china.verify_routes(line + '\n' + self.full, self.files[china.PLUS])

    def test_baidu_thumbnail_exceptions_are_exact(self):
        for profile in (self.full, self.split):
            rules = sections(profile)['[Rule]']
            for host in ('t10.baidu.com', 't11.baidu.com', 't12.baidu.com'):
                direct = f'DOMAIN,{host},DIRECT'
                reject = f'DOMAIN-SUFFIX,{host},Reject'
                with self.subTest(profile=len(rules), host=host):
                    self.assertLess(rules.index(direct), rules.index(reject))
        # A missing exception breaks images. A suffix exception disables blocking below it.
        for replacement, host in (('', 't10.baidu.com'),
                                  ('DOMAIN-SUFFIX,t10.baidu.com,DIRECT', 'sub.t10.baidu.com')):
            broken = self.full.replace('DOMAIN,t10.baidu.com,DIRECT', replacement)
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ValueError, host):
                china.verify_routes(broken, self.files[china.PLUS])

    def test_intersection_has_separate_limits(self):
        current = json.loads(self.files[china.SUPPLEMENT])
        for previous in (current['matches'] * 2, current['matches'][:len(current['matches']) // 3]):
            old = {china.SUPPLEMENT: json.dumps(dict(current, matches=previous))}
            with self.assertRaisesRegex(ValueError, 'GeoSite intersection'):
                check_release(self.full, self.split, self.files, old)

    def test_china_relative_drop_even_above_floor(self):
        current = self.files[china.LIST]
        previous = current + ''.join(f'.older-{i}.test\n' for i in range(china.domain_count(current) // 3))
        with self.assertRaisesRegex(ValueError, 'china-max-no-ip.list'):
            check_release(self.full, self.split, self.files, {china.LIST: previous})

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
                     'tiktokcdn.com', 'tiktokcdn-us.com', 'tiktokcdn-eu.com', 'tiktokrow-cdn.com'):
            self.assertGreater(rules.index(f'DOMAIN-SUFFIX,{host},PROXY'), first_ad)
        for domain in ('chatgpt.com', 'openai.com', 'claude.ai', 'chatgpt.livekit.cloud', 'chat.com', 'sora.com'):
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
        self.assertEqual(len(PUBLIC_FILES), 23)
        self.assertEqual(len(set(PUBLIC_FILES)), len(PUBLIC_FILES))
        self.assertIn(china.LIST, PUBLIC_FILES)
        self.assertIn(china.PLUS, PUBLIC_FILES)
        check.side_effect = [None, requests.Timeout(), *([None] * len(PUBLIC_FILES))]
        with patch('builtins.print'):
            verify_pages(60)
        self.assertEqual(check.call_args_list, [call(PROFILE), call(SPLIT), *map(call, PUBLIC_FILES)])
        sleep.assert_called_once()
        check.side_effect = ValueError('old')
        with self.assertRaises(ValueError):
            verify_pages(0)


if __name__ == '__main__':
    unittest.main()
