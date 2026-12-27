"""Behavior and failure boundaries of the local and standalone profiles."""
from itertools import product
import json
from pathlib import Path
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
        self.assertEqual(len(rows), 69)
        self.assertEqual(sum(row.startswith(('RULE-SET,', 'DOMAIN-SET,')) for row in rows), 9)
        self.assertEqual(sum(map(len, mobile.GUARDS.values())), 22)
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

    def test_domestic_services_use_exact_remote_rules_and_direct_dns(self):
        hosts = ('notify-svc-main-r1.whinbrook.com', 'notify-svc-async.whinbrook.com',
                 'c-gtc.getui.net', 'talk.bz.getui.com', 'sdk-open-phone.getui.com', 'sis.jpush.io')
        self.check_remote_direct_hosts(hosts)

    def check_remote_direct_hosts(self, hosts):
        priority = mobile.DIRECTORY / 'priority-direct.list'
        items = self.files[priority].splitlines()
        rows = self.local['[Rule]']
        self.assertIn('direct-dns-server = https://dns.alidns.com/dns-query, https://doh.pub/dns-query',
                      self.local['[General]'])
        self.assertIn('dns-direct-system = false', self.local['[General]'])
        neighbours = {name for host in hosts for name in
                      ('sub.' + host, host.partition('.')[2], 'other.' + host.partition('.')[2])}
        hits = domain_matches(rows, self.files, set(hosts) | neighbours)
        offline = domain_matches(self.offline['[Rule]'], self.files, hosts)
        for host in hosts:
            with self.subTest(host=host):
                self.assertIn('DOMAIN,' + host, items)
                self.assertNotIn(f'DOMAIN,{host},DIRECT', rows)
                self.assertEqual(next(iter(hits[host].items()), None), (priority, 'DIRECT'))
                self.assertEqual(offline[host].get(None), 'DIRECT')
        for host in neighbours:
            self.assertNotIn(priority, hits[host], host)

    def test_apple_downloads_are_exact_and_revert_to_proxy_without_priority_list(self):
        hosts = ('s.mzstatic.com', 'apps.mzstatic.com', 'is1-ssl.mzstatic.com',
                 'updates.cdn-apple.com', 'swcdn.apple.com', 'osxapps.itunes.apple.com')
        self.check_remote_direct_hosts(hosts)
        controls = {'apple.com', 'mzstatic.com', 'cdn-apple.com', 'itunes.apple.com',
                    'www.apple.com', 'gateway.icloud.com', 'www.icloud.com', 'bag.itunes.apple.com',
                    'idmsa.apple.com', 'appleid.apple.com', 'buy.itunes.apple.com', 'ocsp2.apple.com',
                    'cstat.cdn-apple.com', 'updates-http.cdn-apple.com', 'ipcdn.apple.com',
                    'publicassets.cdn-apple.com', 'is1.mzstatic.com', 'is2-ssl.mzstatic.com',
                    'notis1-ssl.mzstatic.com', 'is1-ssl-alt.mzstatic.com'}
        controls.update('sub.' + host for host in hosts)
        for profile in (self.local, self.offline):
            hits = domain_matches(profile['[Rule]'], self.files, controls)
            for host in controls:
                self.assertEqual(next(iter(hits[host].values()), None), 'PROXY', host)
        priority = mobile.DIRECTORY / 'priority-direct.list'
        hits = domain_matches(self.local['[Rule]'], {**self.files, priority: ''}, hosts)
        for host in hosts:
            self.assertEqual(next(iter(hits[host].values()), None), 'PROXY', host)

    def test_store_image_rule_does_not_widen_or_add_a_local_guard(self):
        priority = mobile.DIRECTORY / 'priority-direct.list'
        host = 'is1-ssl.mzstatic.com'
        row = f'DOMAIN,{host}'
        self.assertEqual(self.files[priority].splitlines().count(row), 1)
        self.assertNotIn(row, mobile.GUARDS['priority-direct'])
        controls = {'sub.' + host, 'is2-ssl.mzstatic.com', host + '.example', 'mzstatic.com'}
        before = {**self.files, priority: self.files[priority].replace(row + '\n', '')}
        rules = self.local['[Rule]']
        old = domain_matches(rules, before, controls | {host})
        new = domain_matches(rules, self.files, controls | {host})
        self.assertEqual(next(iter(old[host].values())), 'PROXY')
        self.assertEqual(next(iter(new[host].items())), (priority, 'DIRECT'))
        for name in controls:
            self.assertEqual(old[name], new[name], name)

    def test_core_rules_all_512_combinations_and_offline(self):
        samples = json.loads(Path(__file__).with_name('routing-cases.json').read_text(encoding='utf-8'))
        core = {host: policy for policy, hosts in samples['guard'].items() for host in hosts}
        self.assertEqual(len(core), 22)
        online = {host: policy for policy, hosts in samples['online'].items() for host in hosts}
        self.assertTrue(core.keys().isdisjoint(online))
        all_cases = {**core, **online}
        # Exact thumbnail hosts are exempt. Their children and ad endpoints are still blocked.
        for host in ('sub.t10.baidu.com', 'sub.t11.baidu.com', 'sub.t12.baidu.com',
                     'mobads.baidu.com', 'ads.tiktok.com'):
            all_cases[host] = 'REJECT'
        for host in ('example.amazonaws.com', 'aws.amazon.com', 'www.amazon.com'):
            all_cases[host] = 'PROXY'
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
        self.assertNotIn('DOMAIN-KEYWORD,aws', self.files[manual].splitlines())
        with self.assertRaises(ValueError):
            self.check(changes={manual: self.files[manual] + 'DOMAIN-KEYWORD,aws\n'})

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
