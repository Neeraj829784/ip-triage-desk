from dataclasses import dataclass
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


MAX_ENTRIES = 25


@dataclass(frozen=True)
class InputNote:
    position: int
    value: str
    reason: str


@dataclass(frozen=True)
class BatchInput:
    addresses: tuple[IPv4Address, ...]
    notes: tuple[InputNote, ...]


def validate_batch(raw: str) -> BatchInput:
    """Apply the submission limit before validating or deduplicating entries."""
    entries = [part.strip() for part in raw.replace(",", "\n").splitlines() if part.strip()]
    if not entries:
        raise InvalidAddress("Enter one public IPv4 address.")
    if len(entries) > MAX_ENTRIES:
        raise InvalidAddress(f"Limit of {MAX_ENTRIES} entries exceeded. No addresses were checked.")

    first_seen = {}
    notes = []
    for position, value in enumerate(entries, 1):
        try:
            address = validate_address(value)
        except InvalidAddress as error:
            notes.append(InputNote(position, value, f"Skipped. {error}"))
            continue
        if address in first_seen:
            notes.append(InputNote(position, value, f"Duplicate of entry {first_seen[address]}."))
        else:
            first_seen[address] = position
    return BatchInput(tuple(first_seen), tuple(notes))
