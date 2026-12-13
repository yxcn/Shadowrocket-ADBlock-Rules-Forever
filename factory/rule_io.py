"""Paths, timestamps and the common list format for rule sources."""
from pathlib import Path
import time

FACTORY = Path(__file__).resolve().parent
RESULTANT = FACTORY / 'resultant'


def timestamp():
    return time.strftime('%Y-%m-%d %H:%M:%S')


def write_list(path, title, stamp, hosts):
    with path.open('w', encoding='utf-8') as output:
        output.write(f'# {title}: {stamp}\n')
        output.writelines(host + '\n' for host in hosts)
