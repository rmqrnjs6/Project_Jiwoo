"""Offline deterministic tests; no ORM, provider API or DNS requests."""
import unittest

from app.quality_checks import check_judgment_evidence, inspect_source_url


class QualityGateTests(unittest.TestCase):
    def test_invalid_source_urls_are_not_public_candidates(self):
        for url in (
            "https://[bad", "https://example.com:99999", "http://100.64.0.1/",
            "http://0x7f000001/", "http://0177.0.0.1/", "http://127.0.0.1/",
            "http://[::ffff:127.0.0.1]/", "https://printer/internal",
            "https://foo.local/a", "https://bad_host.example.com/",
            "https://example.com:/", "https://example.com:0/", "https://example.com/ a",
            "https://example.com\\evil", "https://example.com../",
            "https://[2606:4700:4700::1111]extra/",
        ):
            with self.subTest(url=url):
                c = inspect_source_url(url)
                self.assertFalse(c["url_structure_valid"] and c["host_is_public"])
                self.assertFalse(c["network_request_performed"])

    def test_valid_looking_is_not_verified(self):
        for url in ("https://example.com/report", "https://8.8.8.8/",
                    "https://[2606:4700:4700::1111]/", "https://한글.com/"):
            with self.subTest(url=url):
                c = inspect_source_url(url)
                self.assertTrue(c["url_structure_valid"] and c["host_is_public"])
                self.assertFalse(c["network_request_performed"])
        self.assertTrue(inspect_source_url("https://name@example.com/")["embedded_credentials"])

    def test_evidence_set_must_match_exactly(self):
        evidence = [(1, "VERIFIED"), (2, "UNVERIFIED")]
        for assessments in (
            [(1, "SUPPORT", 1., 1.)],
            [(1, "SUPPORT", 1., 1.), (1, "SUPPORT", 1., 1.)],
            [(1, "SUPPORT", 1., 1.), (3, "SUPPORT", 1., 1.)],
        ):
            with self.assertRaises(ValueError):
                check_judgment_evidence("SUPPORTED", evidence, assessments)

    def test_resolution_requires_matching_relevant_usable_evidence(self):
        for source, stance, relevance, reliability in (
            ("VERIFIED", "NEUTRAL", 1., 1.), ("VERIFIED", "CONTRADICT", 1., 1.),
            ("VERIFIED", "SUPPORT", 0., 1.), ("VERIFIED", "SUPPORT", 1., 0.),
            ("INVALID", "SUPPORT", 1., 1.), ("DISPUTED", "SUPPORT", 1., 1.),
        ):
            with self.subTest(source=source, stance=stance):
                with self.assertRaises(ValueError):
                    check_judgment_evidence("SUPPORTED", [(1, source)], [(1, stance, relevance, reliability)])
        check_judgment_evidence("SUPPORTED", [(1, "UNVERIFIED")], [(1, "SUPPORT", 1., .6)])
        check_judgment_evidence("CONTRADICTED", [(1, "VERIFIED")], [(1, "CONTRADICT", .8, .9)])
        check_judgment_evidence("UNCERTAIN", [(1, "INVALID")], [(1, "UNKNOWN", 0., 0.)])


if __name__ == "__main__":
    unittest.main()
