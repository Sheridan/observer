"""Unit tests for the preferred-family address ordering of the transport chain."""

import socket

from observer.familytransport import order_addresses

# Fake resolver output mixing both families, in a resolver-chosen interleaved order.
RESOLVED_ADDRESSES = [
    (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('10.0.0.1', 443)),
    (socket.AF_INET6, socket.SOCK_STREAM, 6, '', ('::1', 443, 0, 0)),
    (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('10.0.0.2', 443)),
    (socket.AF_INET6, socket.SOCK_STREAM, 6, '', ('fe80::1', 443, 0, 0)),
]


def dialed_addresses(ordered_infos):
    """The address part of each getaddrinfo result, in dialing order."""
    return [info[4][0] for info in ordered_infos]


def test_ipv6_preference_dials_the_ipv6_addresses_first():
    """With the ipv6 preference the IPv6 addresses come first in resolver order, the IPv4 ones follow unchanged."""
    assert dialed_addresses(order_addresses(RESOLVED_ADDRESSES, 'ipv6')) == \
        ['::1', 'fe80::1', '10.0.0.1', '10.0.0.2']


def test_ipv4_preference_dials_the_ipv4_addresses_first():
    """With the ipv4 preference the IPv4 addresses come first in resolver order, the IPv6 ones follow unchanged."""
    assert dialed_addresses(order_addresses(RESOLVED_ADDRESSES, 'ipv4')) == \
        ['10.0.0.1', '10.0.0.2', '::1', 'fe80::1']


def test_single_family_resolver_output_keeps_its_order():
    """When the resolver returns addresses of one family only, the preference reorders nothing."""
    single_family = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('10.0.0.1', 443)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('10.0.0.2', 443)),
    ]
    for preferred_protocol in ('ipv6', 'ipv4'):
        assert dialed_addresses(order_addresses(single_family, preferred_protocol)) == \
            ['10.0.0.1', '10.0.0.2']