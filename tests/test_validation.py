import socket
from ipaddress import IPv4Address
from unittest.mock import patch

import pytest
from werkzeug.datastructures import MultiDict

from app import app
from validation import validate_address


@pytest.mark.parametrize("value", ["8.8.8.8", " \t8[.]8[.]8[.]8\n"])
def test_normalizes_to_one_ipv4_address(value):
    assert validate_address(value) == IPv4Address("8.8.8.8")


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("", "Enter one public IPv4 address."),
        ("abc", "Enter four decimal octets"),
        ("8.8.8.8/32", "Enter four decimal octets"),
        ("008.8.8.8", "Enter four decimal octets"),
        ("8.8.8.8,1.1.1.1", "Enter one IPv4 address at a time."),
        ("8.8.8.8\n1.1.1.1", "Enter one IPv4 address at a time."),
        ("2001:db8::1", "IPv6 is unsupported."),
        ("::ffff:8.8.8.8", "IPv6 is unsupported."),
        ("10[.]0[.]0[.]5", "Use a public unicast IPv4 address."),
        ("127.0.0.1", "Use a public unicast IPv4 address."),
        ("100.64.0.1", "Use a public unicast IPv4 address."),
        ("169.254.0.1", "Use a public unicast IPv4 address."),
        ("224.0.0.1", "Use a public unicast IPv4 address."),
        ("255.255.255.255", "Use a public unicast IPv4 address."),
        ("192.0.0.170", "Use a public unicast IPv4 address."),
        ("192.88.99.2", "Use a public unicast IPv4 address."),
        ("198.18.0.1", "Use a public unicast IPv4 address."),
        ("192.0.2.1", "Use a public unicast IPv4 address."),
        ("198.51.100.1", "Use a public unicast IPv4 address."),
        ("203.0.113.1", "Use a public unicast IPv4 address."),
    ],
)
def test_skips_invalid_or_nonpublic_input_without_network(value, message):
    with app.test_client() as client, patch.object(socket, "socket") as outbound_socket:
        response = client.post("/lookup", data={"ip": value})

    assert response.status_code == 400
    assert "Skipped" in response.text
    assert message in response.text
    outbound_socket.assert_not_called()


def test_rejects_repeated_form_fields():
    with app.test_client() as client:
        response = client.post("/lookup", data=MultiDict([("ip", "8.8.8.8"), ("ip", "1.1.1.1")]))

    assert response.status_code == 400
    assert "Enter one IPv4 address at a time." in response.text
