"""Published Shadowrocket configurations and pre-deployment checks."""

from pathlib import Path
from dns_rules import compact, verify_dns

ROOT = Path(__file__).resolve().parent.parent
CONFIG_NAMES = (
    'sr_top500_whitelist_ad_plus',
    'sr_cnip_ad_plus_dns',
)


def check_files(actual, expected):
    if actual != expected:
        raise SystemExit(f'Missing: {sorted(expected - actual)}, unexpected: {sorted(actual - expected)}')


def verify():
    check_files({p.relative_to(ROOT) for p in ROOT.rglob('*.conf')},
                {Path(name + '.conf') for name in CONFIG_NAMES})
    check_files({p.stem for p in (ROOT / 'figure').glob('*.png')}, set(CONFIG_NAMES))

    gfw_rules = (ROOT / 'factory/resultant/gfw.list').read_text(encoding='utf-8')
    raw_block = '# Official GFWList (exceptions first)\n' + gfw_rules + '\n# End of GFWList'
    for name in CONFIG_NAMES:
        content = (ROOT / (name + '.conf')).read_text(encoding='utf-8')
        block = raw_block
        if name == 'sr_cnip_ad_plus_dns':
            verify_dns(content)
            prefix = content.split('# Official GFWList (exceptions first)', 1)[0]
            block = compact(prefix + raw_block)[len(prefix):]
        if not gfw_rules.strip() or content.count(block) != 1:
            raise SystemExit(f'Missing or inconsistent GFWList: {name}')
        before, after = content.split(block)
        if name == 'sr_cnip_ad_plus_dns':
            ordered = 'DOMAIN-SUFFIX,openai.com,AI' in before and 'DOMAIN-SET,' in after
        else:
            top500 = (ROOT / 'factory/resultant/top500_direct.list').read_text().splitlines()
            first_domain = next(line for line in top500 if line and not line.startswith('#'))
            ordered = f'DOMAIN-SUFFIX,{first_domain},Direct' in after
        if not ordered:
            raise SystemExit(f'Incorrect GFWList priority: {name}')
        lines = set(content.lower().splitlines())
        required = {'[general]', '[rule]', 'final,proxy', 'geoip,cn,direct'}
        if name == 'sr_cnip_ad_plus_dns':
            required.update({'[proxy group]', 'domain-suffix,openai.com,ai'})
        has_ad_rules = any(line.endswith(',reject') for line in lines)
        if required - lines or '{{' in content or not has_ad_rules:
            raise SystemExit(f'Incomplete configuration: {name}')
        if not (ROOT / 'figure' / (name + '.png')).read_bytes().startswith(b'\x89PNG\r\n\x1a\n'):
            raise SystemExit(f'Invalid QR image: {name}')


if __name__ == '__main__':
    verify()
