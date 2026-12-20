"""Behavior and failure boundaries of the local and standalone profiles."""
from itertools import product
import re
import unittest
from unittest.mock import patch

import china
import mobile
from dns_rules import suffixes
from publications import (BUILD_FILES, MOBILE, OFFLINE, PROFILE, SPLIT, sections)
from verify_pages import PUBLIC_FILES


def domain_matches(rows, files, hosts):
    """Keep the first candidate per source in priority order; no IP/DNS inference."""
    by_ref = {mobile.reference(path): path for path in mobile.SETS}
    parents = {host: set(suffixes(host)) for host in hosts}
    candidates = {host: {} for host in hosts}
    for line in rows:
        if line == mobile.CHINA:
            direct = set(files[mobile.CHINA_FILE].lower().splitlines())
            for host in hosts:
                if host in direct or any('.' + h in direct for h in parents[host]):
                    candidates[host][mobile.CHINA_FILE] = 'DIRECT'
            continue
        path = by_ref.get(line)
        if path:
            rules = (item + ',' + mobile.SETS[path] for item in files[path].splitlines())
        else:
            rules = [line]
        for row in rules:
            if row.startswith(('IP-CIDR,', 'GEOIP,', 'FINAL,')):
                continue
            kind, name, policy = row.split(',')
            if kind == 'URL-REGEX':
                match = re.compile(name)
            for host in hosts:
                if (kind == 'DOMAIN' and name.lower() == host
                        or kind == 'DOMAIN-SUFFIX' and name.lower() in parents[host]
                        or kind == 'DOMAIN-KEYWORD' and name.lower() in host
                        or kind == 'URL-REGEX' and match.search('https://' + host + '/')):
                    candidates[host].setdefault(path, policy)
    return candidates


class MobileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {path: path.read_text(encoding='utf-8') for path in BUILD_FILES}
        cls.source = sections(PROFILE.read_text(encoding='utf-8'))
        cls.local = sections(cls.files[MOBILE], china_ref=mobile.CHINA)
        cls.offline = sections(cls.files[OFFLINE], china_ref=None)

    def check(self, *, rows=None, offline=None, changes=None, previous=None):
        local = self.local if rows is None else {**self.local, '[Rule]': rows}
        result = self.offline if offline is None else {**self.offline, '[Rule]': offline}
        mobile.check(self.source, local, result, {**self.files, **(changes or {})},
                     self.files[china.PLUS], previous or {})

    def test_manifest_and_pinned_exceptions(self):
        self.check()
        rows = self.local['[Rule]']
        self.assertEqual(len(rows), 65)
        self.assertEqual(sum(row.startswith(('RULE-SET,', 'DOMAIN-SET,')) for row in rows), 9)
        self.assertEqual(sum(map(len, mobile.GUARDS.values())), 18)
        self.assertEqual(len(mobile.LISTS), 9)
        self.assertTrue({MOBILE, OFFLINE, *mobile.LISTS} <= set(PUBLIC_FILES))
        self.assertEqual(self.files[mobile.CHINA_FILE], self.files[china.PLUS])
        exceptions = self.files[mobile.DIRECTORY / 'priority-direct.list'].splitlines()
        self.assertTrue(mobile.GUARDS['priority-direct'] <= set(exceptions))
        self.assertTrue(all(item.startswith('DOMAIN,') for item in exceptions))
        self.assertNotIn('update-url', self.files[MOBILE].lower())
        self.assertNotIn('policy-select-name', self.files[MOBILE].lower())
        self.assertNotRegex(self.files[OFFLINE].lower(), 'rule-set,|domain-set,|update-url|policy-select-name')
        self.assertGreater(len(self.offline['[Rule]']), 150000)

    def test_core_rules_all_512_combinations_and_offline(self):
        protected = {
            'DIRECT': 't10.baidu.com t11.baidu.com t12.baidu.com',
            'AI': ('api.openai.com chatgpt.com cdn.oaistatic.com files.oaiusercontent.com '
                   'api.anthropic.com claude.ai claude.com claudeusercontent.com'),
            'PROXY': ('api-h2.tiktokv.com api.tiktokv.eu api.tiktokv.us www.tiktok.com '
                      'v45.tiktokcdn.com v45.tiktokcdn-us.com v16.tiktokcdn-eu.com'),
        }
        online = {
            'DIRECT': 'www.baidu.com m.baidu.com pan.baidu.com www.qq.com www.taobao.com',
            'REJECT': ('sub.t10.baidu.com sub.t11.baidu.com sub.t12.baidu.com hm.baidu.com '
                       'mobads.baidu.com ads.tiktok.com analytics.tiktok.com'),
            'PROXY': 'www.capcut.com lv-api.ulikecam.com chat.qwen.ai www.google.com',
        }
        core = {host: target for target, hosts in protected.items() for host in hosts.split()}
        all_cases = {**core, **{host: target for target, hosts in online.items() for host in hosts.split()}}
        for profile in (self.local, self.offline):
            hits = domain_matches(profile['[Rule]'], self.files, all_cases)
            for host, policy in all_cases.items():
                self.assertEqual(next(iter(hits[host].values()), None), policy, host)
            if profile is self.offline:
                continue
            for host in core:
                self.assertIsNotNone(next(iter(hits[host])), host)  # remote before guard
            for flags in product((False, True), repeat=9):
                missing = {path for path, failed in zip(mobile.LISTS, flags) if failed}
                for host, policy in core.items():
                    first = next((p for path, p in hits[host].items() if path not in missing), None)
                    self.assertEqual(first, policy, (host, missing))

    def test_rejects_reference_and_fallback_drift(self):
        data = self.local['[Rule]']
        refs = [i for i, row in enumerate(data) if row.startswith('RULE-SET,')]
        for index in refs:
            for changed in (data[index].replace('rules/v2/', 'rules/'), data[index] + ',DIRECT'):
                with self.assertRaises(ValueError):
                    self.check(rows=data[:index] + [changed] + data[index+1:])
        for i in refs[:2] + [refs[3]]:
            bad = data.copy()
            bad[i], bad[i+1] = bad[i+1], bad[i]
            with self.assertRaises(ValueError):
                self.check(rows=bad)
        bad = data.copy()
        bad[refs[1]], bad[refs[0]] = bad[refs[0]], bad[refs[1]]
        with self.assertRaises(ValueError):
            self.check(rows=bad)
        with self.assertRaises(ValueError):
            self.check(offline=self.offline['[Rule]'][:-5] + self.offline['[Rule]'][-4:])
        for ref in ('RULE-SET,https://example.org/test,AI', mobile.CHINA):
            with self.assertRaises(ValueError):
                sections(self.files[OFFLINE].replace('[Rule]', '[Rule]\n' + ref), china_ref=None)

    def test_empty_injected_truncated_and_mixed_files(self):
        for path in mobile.LISTS:
            content = self.files[path]
            for bad in ('', '<html>error</html>\n', content[:-1], content + 'FINAL,DIRECT\n'):
                with self.subTest(path=path.name, length=len(bad)), self.assertRaises(ValueError):
                    self.check(changes={path: bad})
        ai = mobile.DIRECTORY / 'ai.list'
        content = self.files[ai]
        for bad in (content.replace('openai.com', 'example.com'), content + 'DOMAIN-SUFFIX,a.org,AI\n',
                    content + 'DOMAIN-SUFFIX,ai\n', content + content.splitlines(keepends=True)[0]):
            with self.assertRaises(ValueError):
                mobile.guard_rows(ai, mobile.set_items(ai, bad))
        with self.assertRaises(ValueError):
            self.check(previous={ai: content * 2})
        manual = mobile.DIRECTORY / 'manual-proxy.list'
        with self.assertRaises(ValueError):
            self.check(changes={manual: self.files[manual].replace('DOMAIN-KEYWORD,aws', 'DOMAIN-KEYWORD,xyz')})

    def test_extra_core_list_domains_do_not_change_local_profile(self):
        rule = 'DOMAIN-SUFFIX,openai.com,AI'
        source = self.source['[Rule]'].copy()
        source.insert(source.index(rule) + 1, 'DOMAIN-SUFFIX,api.example.org,AI')
        new, _, files = mobile.render(PROFILE.read_text(encoding='utf-8'), source, self.files[china.PLUS])
        self.assertEqual(new, self.files[MOBILE])
        self.assertIn('DOMAIN-SUFFIX,api.example.org\n', files[mobile.DIRECTORY / 'ai.list'])

    def test_aliases_must_follow_the_same_rejected_network(self):
        for host in mobile.ALIASES:
            with self.assertRaises(ValueError):
                mobile.canonical(['IP-CIDR,192.0.2.0/24,Reject', f'IP-CIDR,{host},Reject'])
        with self.assertRaises(ValueError):
            mobile.canonical(['IP-CIDR,117.139.16.0/22,Reject', 'IP-CIDR,117.139.18.141/22,Proxy'])

    def test_bad_mobile_release_is_never_written(self):
        from build_confs import build
        bad = {**self.files, MOBILE: self.files[MOBILE].replace(',chatgpt.com,AI', ',chatgpt.com,PROXY')}
        with patch('build_confs.render_release', return_value=(PROFILE.read_text(), SPLIT.read_text(), bad)), \
                patch('build_confs.tempfile.NamedTemporaryFile') as write:
            with self.assertRaises(ValueError):
                build('test')
            write.assert_not_called()


if __name__ == '__main__':
    unittest.main()
