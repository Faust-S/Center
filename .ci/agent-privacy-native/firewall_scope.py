"""Verify active firewall address filters by exact interval equivalence."""
import ipaddress
import json
from pathlib import Path
import sys

IPV4 = ('0.0.0.0/2', '64.0.0.0/3', '96.0.0.0/4', '112.0.0.0/5',
        '120.0.0.0/6', '124.0.0.0/7', '126.0.0.0/8', '128.0.0.0/1')
IPV6 = ('::/1', '8000::/1')
EXPECTED = {
    'IPV4': ((4, 0, int(ipaddress.IPv4Address('126.255.255.255'))),
             (4, int(ipaddress.IPv4Address('128.0.0.0')), 2**32-1)),
    'IPV6': ((6, 0, 2**128-1),),
}


def intervals(values):
    if type(values) is not list or not values or len(values) > 128:
        raise ValueError('address_list_invalid')
    rows = []
    for value in values:
        if type(value) is not str or not value or len(value) > 256 or '%' in value:
            raise ValueError('address_invalid')
        if '-' in value:
            left, right = map(ipaddress.ip_address, value.split('-'))
            if left.version != right.version or int(left) > int(right):
                raise ValueError('range_invalid')
            rows.append((left.version, int(left), int(right)))
        else:
            net = ipaddress.ip_network(value, strict=True)
            rows.append((net.version, int(net.network_address), int(net.broadcast_address)))
    merged = []
    for version, lo, hi in sorted(rows):
        if merged and merged[-1][0] == version and lo <= merged[-1][2] + 1:
            _, start, end = merged[-1]
            merged[-1] = (version, start, max(end, hi))
        else:
            merged.append((version, lo, hi))
    return tuple(merged)


def verified(family, values):
    try:
        return intervals(values) == EXPECTED[family]
    except (ValueError, TypeError, KeyError):
        return False


def check_input(family, raw):
    if family not in EXPECTED or type(raw) is not str or len(raw) > 32768:
        return 4
    try:
        rows = json.loads(raw)
    except (ValueError, TypeError):
        return 4
    try:
        actual = intervals(rows)
    except (ValueError, TypeError):
        return 2
    return 0 if actual == EXPECTED[family] else 3


def main():
    try:
        if len(sys.argv) == 2:
            raw = sys.stdin.read(32769)
        elif len(sys.argv) == 4 and sys.argv[2] == '--file':
            with Path(sys.argv[3]).open(encoding='utf-8-sig') as source:
                raw = source.read(32769)
        else:
            return 4
        return check_input(sys.argv[1], raw)
    except (ValueError, TypeError, OSError):
        return 4


if __name__ == '__main__':
    sys.exit(main())
