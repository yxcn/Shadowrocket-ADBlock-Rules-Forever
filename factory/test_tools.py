"""Exercise the optional tools with local data and mocked HTTP only."""
import unittest
from unittest.mock import Mock, patch

import scanner
from ad import download_rules


@patch('builtins.print', new=Mock())
class ToolTests(unittest.TestCase):
    @patch('scanner.requests.get')
    def test_only_retry_connection_failures(self, get):
        get.side_effect = [Mock(status_code=404), OSError(), Mock(), OSError(), OSError()]
        proxy, direct = scanner.scan(['a.test', 'b.test', 'c.test'], 1)
        self.assertEqual(proxy, ['c.test'])
        self.assertCountEqual(direct, ['a.test', 'b.test'])
        hosts = ['www.a.test', 'www.b.test', 'b.test', 'www.c.test', 'c.test']
        self.assertEqual([c.args[0] for c in get.call_args_list], ['http://' + h for h in hosts])

    def test_legacy_retry_limit(self):
        for fetch, waits in [(scanner.fetch_html, 5), (download_rules, 4)]:
            with self.subTest(fetch=fetch.__name__), patch('requests.get') as get, patch('time.sleep') as sleep:
                get.return_value.status_code = 503
                self.assertRaises(SystemExit, fetch, 'https://example.test')
                self.assertEqual((get.call_count, sleep.call_count), (5, waits))


if __name__ == '__main__':
    unittest.main()
