"""Offline byte comparison. SR_BASELINE may point to a saved release directory."""
import hashlib
import os
from pathlib import Path
import re
import unittest

from build_confs import render_release, rule
from publications import BUILD_FILES, CONFIG_NAMES, PROFILE, ROOT, SPLIT


class RebuildTests(unittest.TestCase):
    def test_dns_plus_byte_for_byte(self):
        self.assertEqual(CONFIG_NAMES, ('sr_cnip_ad_plus_dns', 'sr_cnip_ad_plus_dns_split',
                                        'sr_cnip_ad_plus_dns_mobile', 'sr_cnip_ad_plus_dns_offline'))
        baseline = Path(os.environ.get('SR_BASELINE', ROOT))
        original = (baseline / PROFILE.name).read_bytes()
        stamp = re.search(rb'^# build time: UTC ([0-9-]+ [0-9:]+)$', original, re.M)
        self.assertIsNotNone(stamp, 'Missing build time')
        full, split, files = render_release(stamp[1].decode('ascii'))
        self.assertEqual(set(files), set(BUILD_FILES))
        for path, content in {PROFILE: full, SPLIT: split, **files}.items():
            relative = path.relative_to(ROOT)
            with self.subTest(path=relative):
                expected = (baseline / relative).read_bytes()
                actual = content.encode('utf-8')
                if actual != expected:
                    self.fail(f'{relative} differs: expected {hashlib.sha256(expected).hexdigest()}, '
                              f'got {hashlib.sha256(actual).hexdigest()}')

    def test_rule_formats(self):
        for host in ('192.0.2.5', '2001:db8::1', '::1', 'fe80::a%en0',
                     '1:2:3:4:5:6:7:8', '1:2:3:4:5:6:192.0.2.1', '::ffff:192.0.2.1'):
            mask = '/128' if ':' in host else '/32'
            self.assertEqual(rule(host, 'Proxy'), f'IP-CIDR,{host}{mask},Proxy')
        for cidr in ('192.0.2.0/24', '2001:db8::/32'):
            self.assertEqual(rule(cidr, 'Direct'), f'IP-CIDR,{cidr},Direct')
        self.assertEqual(rule('# note', 'Proxy'), '# note')
        self.assertEqual(rule('x', 'Direct'), 'DOMAIN-SUFFIX,x,Direct')
        self.assertEqual(rule('keyword', 'Reject'), 'DOMAIN-KEYWORD,keyword,Reject')
        self.assertEqual(rule('example.com', 'AI'), 'DOMAIN-SUFFIX,example.com,AI')


if __name__ == '__main__':
    unittest.main()
