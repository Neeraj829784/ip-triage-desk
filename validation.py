from ipaddress import IPv4Address, IPv4Network, ip_address


class InvalidAddress(ValueError):
    """An address was skipped before lookup."""


IETF_ASSIGNMENTS = IPv4Network("192.0.0.0/24")
GLOBAL_IETF_ANYCAST = {IPv4Address("192.0.0.9"), IPv4Address("192.0.0.10")}
FORMER_RELAY_RANGE = IPv4Network("192.88.99.0/24")


def validate_address(raw: str) -> IPv4Address:
    """Return one supported public unicast IPv4 address."""
    normalized = raw.strip().replace("[.]", ".")
    if not normalized:
        raise InvalidAddress("Enter one public IPv4 address.")
    if "," in normalized or any(character.isspace() for character in normalized):
        raise InvalidAddress("Enter one IPv4 address at a time.")

    try:
        address = ip_address(normalized)
    except ValueError as error:
        raise InvalidAddress("Enter four decimal octets separated by dots or [.] separators.") from error

    if not isinstance(address, IPv4Address):
        raise InvalidAddress("IPv6 is unsupported. Enter one public IPv4 address.")

    # Older Python 3.12 builds classify parts of these IANA ranges as global.
    if (
        not address.is_global
        or address.is_multicast
        or address.is_reserved
        or address in FORMER_RELAY_RANGE
        or (address in IETF_ASSIGNMENTS and address not in GLOBAL_IETF_ANYCAST)
    ):
        raise InvalidAddress(
            "Use a public unicast IPv4 address. Private, shared, loopback, multicast "
            "and other special-use addresses are skipped."
        )

    return address
