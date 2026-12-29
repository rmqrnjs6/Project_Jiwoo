"""Provider boundary regressions with in-memory evidence and a mocked OpenAI client."""
import unittest
from types import SimpleNamespace

from app.judgment_engine import (
    EngineDecision, EvidenceAssessment, EvidenceStance,
    JudgmentProviderError, OpenAIJudgmentProvider,
)
from app.models import EvidenceSourceType, JudgmentConclusion, ResolutionState, SourceVerificationStatus
from app.source_verification import LocalMetadataVerificationProvider


def evidence(status=SourceVerificationStatus.UNVERIFIED, url="https://example.com/"):
    return SimpleNamespace(
        id=1, content="A", claimed_source_type=EvidenceSourceType.PRIMARY,
        source_verification_status=status, verified_source_type=None,
        effective_source_type=EvidenceSourceType.PRIMARY, source_url=url,
        claimed_is_primary_source=True, effective_is_primary_source=True,
        reliability_score=.6, reliability_source="USER_PROVIDED",
    )


def decision(stance=EvidenceStance.SUPPORT):
    return EngineDecision(
        conclusion=JudgmentConclusion.SUPPORTED, confidence=.7,
        resolution_state=ResolutionState.RESOLVED, position_text="A is supported.",
        reasoning_summary="Synthetic evidence assessment.",
        evidence_assessments=[EvidenceAssessment(
            evidence_id=1, stance=stance, relevance=1., reliability=.6, rationale="Synthetic.")],
    )


class FakeResponses:
    def __init__(self, result):
        self.calls = 0
        self.result = result

    def parse(self, **kwargs):
        self.calls += 1
        return SimpleNamespace(output_parsed=self.result)


class ProviderQualityTests(unittest.TestCase):
    def test_local_verifier_rejects_malformed_and_nonpublic_sources(self):
        verifier = LocalMetadataVerificationProvider()
        for url in ("https://[bad", "https://example.com:99999", "http://100.64.0.1/"):
            with self.subTest(url=url):
                result = verifier.verify(evidence=evidence(url=url))
                self.assertEqual(result.status, SourceVerificationStatus.INVALID)
                self.assertFalse(result.checks["network_request_performed"])

    def test_resolved_without_support_is_rejected(self):
        for stance, status in (
            (EvidenceStance.NEUTRAL, SourceVerificationStatus.VERIFIED),
            (EvidenceStance.CONTRADICT, SourceVerificationStatus.UNVERIFIED),
            (EvidenceStance.SUPPORT, SourceVerificationStatus.DISPUTED),
            (EvidenceStance.SUPPORT, SourceVerificationStatus.INVALID),
        ):
            fake = FakeResponses(decision(stance))
            provider = OpenAIJudgmentProvider(client=SimpleNamespace(responses=fake))
            with self.subTest(stance=stance, status=status):
                with self.assertRaises(JudgmentProviderError) as ctx:
                    provider.judge(case=SimpleNamespace(original_input="A"), evidence=[evidence(status)])
                self.assertEqual(ctx.exception.code, "OPENAI_INVALID_RESPONSE")
                self.assertEqual(fake.calls, 1)

    def test_long_metadata_is_counted_before_provider_call(self):
        fake = FakeResponses(decision())
        provider = OpenAIJudgmentProvider(client=SimpleNamespace(responses=fake), max_input_chars=1000)
        with self.assertRaises(JudgmentProviderError) as ctx:
            provider.judge(case=SimpleNamespace(original_input="A"),
                           evidence=[evidence(url="https://example.com/" + "x" * 1400)])
        self.assertEqual(ctx.exception.code, "OPENAI_INPUT_BUDGET_EXCEEDED")
        self.assertEqual(fake.calls, 0)

    def test_mutated_structured_output_is_revalidated(self):
        malformed = decision()
        malformed.position_text = ""
        fake = FakeResponses(malformed)
        provider = OpenAIJudgmentProvider(client=SimpleNamespace(responses=fake))
        with self.assertRaises(JudgmentProviderError) as ctx:
            provider.judge(case=SimpleNamespace(original_input="A"), evidence=[evidence()])
        self.assertEqual(ctx.exception.code, "OPENAI_INVALID_RESPONSE")

    def test_well_formed_output_is_accepted(self):
        fake = FakeResponses(decision())
        provider = OpenAIJudgmentProvider(client=SimpleNamespace(responses=fake))
        result = provider.judge(case=SimpleNamespace(original_input="A"), evidence=[evidence()])
        self.assertEqual(result.conclusion, JudgmentConclusion.SUPPORTED)
        self.assertEqual(fake.calls, 1)


if __name__ == "__main__":
    unittest.main()
