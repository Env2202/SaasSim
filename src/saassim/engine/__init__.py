"""Flag evaluation engine and client API."""

from saassim.engine.client import FeatureFlagClient, create_client
from saassim.engine.engine import FlagEngine
from saassim.engine.reasoning import (
    EvaluationReason,
    EvaluationResult,
    MatchDetail,
    RuleMatch,
    SegmentMatch,
)

__all__ = [
    # Engine
    "FlagEngine",
    # Client
    "FeatureFlagClient",
    "create_client",
    # Reasoning models
    "EvaluationReason",
    "EvaluationResult",
    "MatchDetail",
    "RuleMatch",
    "SegmentMatch",
]

