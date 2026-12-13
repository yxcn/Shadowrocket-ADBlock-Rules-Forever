"""DNS Plus release files and pre-deployment checks."""
from dns_rules import compact, verify_dns
from rule_io import FACTORY, RESULTANT

ROOT = FACTORY.parent
# Release tooling reads the literal manifest without importing this module.
CONFIG_NAMES = ('sr_cnip_ad_plus_dns',)
DNS_NAME, = CONFIG_NAMES
PROFILE = ROOT / f'{DNS_NAME}.conf'
QR_CODE = ROOT / 'figure' / f'{DNS_NAME}.png'
GFW_HEADER = '# Official GFWList (exceptions first)'


def check_files(actual, expected):
    if actual != expected:
        raise SystemExit(f'Missing: {sorted(expected - actual)}, unexpected: {sorted(actual - expected)}')


def check_config(content, rules):
    verify_dns(content)
    if not rules.strip():
        raise SystemExit('Empty GFWList')
    prefix = content.partition(GFW_HEADER)[0]
    block = compact(f'{prefix}{GFW_HEADER}\n{rules}\n# End of GFWList')[len(prefix):]
    before, found, after = content.partition(block)
    if not found or block in after:
        raise SystemExit('Missing or inconsistent GFWList')
    if 'DOMAIN-SET,' not in after or 'DOMAIN-SUFFIX,openai.com,AI' not in before:
        raise SystemExit('Incorrect GFWList priority')
    required = {'[general]', '[proxy group]', '[rule]', 'final,proxy', 'geoip,cn,direct',
                'domain-suffix,openai.com,ai'}
    lines = set(content.lower().splitlines())
    if required - lines or '{{' in content or not any(line.endswith(',reject') for line in lines):
        raise SystemExit('Incomplete DNS Plus configuration')


def verify():
    check_files(set(ROOT.rglob('*.conf')), {PROFILE})
    check_files(set(QR_CODE.parent.glob('*.png')), {QR_CODE})
    check_config(PROFILE.read_text(encoding='utf-8'), (RESULTANT / 'gfw.list').read_text(encoding='utf-8'))
    if not QR_CODE.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'):
        raise SystemExit(f'Invalid QR image: {QR_CODE.name}')


if __name__ == '__main__':
    verify()
