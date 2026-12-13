import unittest
from dns_rules import compact


class DomainRules(unittest.TestCase):
    def test_exact_and_sibling_exceptions(self):
        rules = ('DOMAIN,fonts.example.org,DIRECT\n'
                 'DOMAIN-SUFFIX,ads.example.org,REJECT\n'
                 'DOMAIN-SUFFIX,example.org,PROXY\n')
        self.assertEqual(compact(rules + 'DOMAIN,fonts.example.org,PROXY\n'
                                'DOMAIN-SUFFIX,ads.example.org,DIRECT\n'
                                'DOMAIN-SUFFIX,sub.example.org,DIRECT\n'), rules)

    def test_preserve_non_domain_rules_and_label_boundaries(self):
        rules = ('DOMAIN,example.org,DIRECT\nDOMAIN-SUFFIX,example.org,PROXY\n'
                 'DOMAIN-SUFFIX,notexample.org,REJECT\nURL-REGEX,^https:,PROXY\n'
                 'IP-CIDR,8.8.8.8/32,PROXY\nFINAL,proxy\n')
        self.assertEqual(compact(rules), rules)


if __name__ == '__main__':
    unittest.main()
