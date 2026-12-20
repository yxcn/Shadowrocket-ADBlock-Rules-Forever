"""Paths, timestamps and the common list format for rule sources."""
from pathlib import Path
import time

FACTORY = Path(__file__).resolve().parent
RESULTANT = FACTORY / 'resultant'
BASE_URL = 'https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/'


def check_size(name, size, floor, previous=0):
    if size < floor or size * 5 < previous * 4:
        raise ValueError(f'{name}: {size} rules, minimum {floor}, previous {previous}')


def timestamp():
    return time.strftime('%Y-%m-%d %H:%M:%S')


def write_list(path, title, stamp, hosts):
    with path.open('w', encoding='utf-8') as output:
        output.write(f'# {title}: {stamp}\n')
        output.writelines(host + '\n' for host in hosts)
