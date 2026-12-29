"""Deterministic quality gates. Neither URL plausibility nor stance is factual proof."""
from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from urllib.parse import urlsplit

_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_NONPUBLIC_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa", ".invalid", ".test", ".example", ".onion")


def is_public_looking_host(host: str | None) -> bool:
    if not host:
        return False
    normalized = host.removesuffix(".").casefold()
    if not normalized or "%" in normalized:
        return False
    try:
        address = ipaddress.ip_address(normalized)
    except ValueError:
        try:
            labels = normalized.encode("idna").decode("ascii").split(".")
        except UnicodeError:
            return False
        # Reject single-label names, numeric/alternate IPv4 spelling, reserved
        # local suffixes and malformed labels. DNS resolution is NOT performed.
        if (len(labels) < 2 or len(".".join(labels)) > 253
                or not any(c.isalpha() for c in labels[-1])
                or labels[-1].startswith("0x")
                or any(not _DNS_LABEL.fullmatch(label) for label in labels)
                or normalized.endswith(_NONPUBLIC_SUFFIXES)):
            return False
        return True
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return address.is_global and not (address.is_multicast or address.is_reserved)


def inspect_source_url(url: str) -> dict:
    """Return structural checks only, without DNS lookup or network access."""
    checks = {
        "url_present": True,
        "scheme": None,
        "scheme_supported": False,
        "https": False,
        "host_present": False,
        "host_is_public": False,
        "embedded_credentials": False,
        "url_structure_valid": False,
        "network_request_performed": False,
    }
    if not isinstance(url, str) or any(c.isspace() or ord(c) < 32 or ord(c) == 127 or c == "\\" for c in url):
        return checks
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        # Reading port validates malformed and out-of-range values.
        port = parsed.port
        authority = parsed.netloc.rsplit("@", 1)[-1]
        if authority.startswith("[") and not re.fullmatch(r"\[[^\]]+\](?::[0-9]+)?", authority):
            return checks
        if port == 0 or parsed.netloc.endswith(":"):
            return checks
        checks.update(
            scheme=parsed.scheme,
            scheme_supported=parsed.scheme in {"http", "https"},
            https=parsed.scheme == "https",
            host_present=bool(host),
            host_is_public=is_public_looking_host(host),
            embedded_credentials=parsed.username is not None or parsed.password is not None,
            url_structure_valid=True,
        )
    except (ValueError, UnicodeError):
        pass
    return checks


def check_judgment_evidence(
    conclusion: str,
    evidence: Iterable[tuple[int, str]],
    assessments: Iterable[tuple[int, str, float, float]],
) -> None:
    """Reject inconsistent structured judgments without trying to adjudicate facts."""
    expected = list(evidence)
    actual = list(assessments)
    statuses = dict(expected)
    ids = [item[0] for item in actual]
    if len(statuses) != len(expected):
        raise ValueError("Duplicate evidence supplied to the judgment.")
    if len(set(ids)) != len(ids):
        raise ValueError("The AI judgment contained duplicate evidence assessments.")
    if set(ids) != set(statuses):
        raise ValueError("The AI judgment did not assess exactly the evidence supplied to it.")
    required_stance = {"SUPPORTED": "SUPPORT", "CONTRADICTED": "CONTRADICT"}.get(conclusion)
    if required_stance is None:
        return
    if not any(
        stance == required_stance and relevance > 0 and reliability > 0
        and statuses[evidence_id] not in {"INVALID", "DISPUTED"}
        for evidence_id, stance, relevance, reliability in actual
    ):
        # Invalid/disputed source metadata is not proof the claim is false; it
        # simply cannot alone justify a resolved automated judgment.
        raise ValueError("Resolved judgment has no applicable evidence matching its conclusion.")
