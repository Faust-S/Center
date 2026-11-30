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


FULL = {4: (4, 0, 2**32-1), 6: (6, 0, 2**128-1)}
LOCAL = {'LOCAL_IPV4': 4, 'LOCAL_IPV6': 6}


def covers(family, values):
    if family in LOCAL:
        # An explicit unrestricted token is valid only alone.
        if (type(values) is list and len(values) == 1 and
                type(values[0]) is str and values[0].casefold() == 'any'):
            return True
        actual = intervals(values)
        version = LOCAL[family]
        # The remote filter restricts the rule to this family. Require the
        # entire local address space of that family, not merely loopback.
        return FULL[version] in actual and all(row == FULL[row[0]] for row in actual)
    return intervals(values) == EXPECTED[family]


def verified(family, values):
    try:
        return covers(family, values)
    except (ValueError, TypeError, KeyError):
        return False


def check_input(family, raw):
    if family not in EXPECTED and family not in LOCAL:
        return 4
    if type(raw) is not str or len(raw) > 32768:
        return 4
    try:
        rows = json.loads(raw)
    except (ValueError, TypeError):
        return 4
    try:
        return 0 if covers(family, rows) else 3
    except (ValueError, TypeError, KeyError):
        return 2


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
