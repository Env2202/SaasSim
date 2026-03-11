"""Reasoning models for flag evaluation.

This module provides structured metadata about why a particular
variation was returned during flag evaluation.

Example evaluation result:

    result = client.evaluate("my-feature", user, default=False)
    print(result.value)  # True
    print(result.reason)  # EvaluationReason.RULE_MATCH
    print(result.rule_match.rule_name)  # "Beta users"
"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EvaluationReason(str, Enum):
    """Reason why a particular variation was returned.

    Attributes:
        DISABLED: Flag is disabled, returned default value
        DEFAULT: No rules matched, returned default variation
        RULE_MATCH: A targeting rule matched
        SEGMENT_MATCH: A segment rule matched
        ROLLOUT: User included in rollout percentage
        OFFLINE: Client is offline, returned cached/default value
        ERROR: Error during evaluation, returned default value
        FLAG_NOT_FOUND: Flag does not exist
    """

    DISABLED = "disabled"
    DEFAULT = "default"
    RULE_MATCH = "rule_match"
    SEGMENT_MATCH = "segment_match"
    ROLLOUT = "rollout"
    OFFLINE = "offline"
    ERROR = "error"
    FLAG_NOT_FOUND = "flag_not_found"


class RuleMatch(BaseModel):
    """Details about a rule match during evaluation.

    Attributes:
        rule_name: Name of the matching rule.
        rule_index: Index of the rule in the rules list.
        variation: The variation returned by this rule.
        conditions_matched: List of conditions that matched.
        conditions_evaluated: Total conditions evaluated.
    """

    rule_name: str = Field(description="Name of the matching rule")
    rule_index: int = Field(description="Index of the rule (0-based)")
    variation: Any = Field(description="Variation returned by this rule")
    conditions_matched: list[str] = Field(
        default_factory=list, description="Conditions that matched"
    )
    conditions_evaluated: int = Field(default=0, description="Total conditions evaluated")


class SegmentMatch(BaseModel):
    """Details about a segment match during evaluation.

    Attributes:
        segment_key: Key of the matching segment.
        segment_name: Name of the segment.
        rule_index: Index of the segment rule in the flag rules.
        rules_matched: List of segment rules that matched.
        match_all: Whether segment required all rules to match.
    """

    segment_key: str = Field(description="Key of the matching segment")
    segment_name: str = Field(description="Name of the segment")
    rule_index: int = Field(description="Index of the rule using this segment")
    rules_matched: list[str] = Field(default_factory=list, description="Segment rules matched")
    match_all: bool = Field(default=False, description="Whether all rules were required")


class MatchDetail(BaseModel):
    """Detailed match information for debugging.

    Attributes:
        rule_match: Details if a rule matched.
        segment_match: Details if a segment matched.
        rollout_percentage: Rollout percentage applied.
        rollout_included: Whether user was included in rollout.
        bucket_value: The bucket value computed for rollout (0-100).
    """

    rule_match: RuleMatch | None = Field(default=None, description="Rule match details")
    segment_match: SegmentMatch | None = Field(default=None, description="Segment match details")
    rollout_percentage: int | None = Field(default=None, description="Rollout percentage")
    rollout_included: bool | None = Field(default=None, description="User included in rollout")
    bucket_value: float | None = Field(default=None, description="Bucket value for rollout")


class EvaluationResult(BaseModel):
    """Complete result of a flag evaluation.

    This contains the final value plus all reasoning metadata
    explaining how the value was determined.

    Attributes:
        flag_key: The flag key that was evaluated.
        value: The final variation value.
        reason: Why this value was returned.
        variation_index: Index of the variation in the flag's variations list.
        match_detail: Detailed match information.
        default_value: The default value passed by the caller.
        timestamp: When this evaluation occurred (ISO 8601).
        flag_version: Version of the flag configuration.
        config_version: Version of the overall configuration.

    Example:
        ```python
        result = client.evaluate("new-feature", user, default=False)
        if result.value:
            print(f"Feature enabled because: {result.reason}")
            if result.match_detail and result.match_detail.rule_match:
                print(f"Matched rule: {result.match_detail.rule_match.rule_name}")
        ```
    """

    flag_key: str = Field(description="The flag key that was evaluated")
    value: Any = Field(description="The final variation value")
    reason: EvaluationReason = Field(description="Why this value was returned")
    variation_index: int | None = Field(
        default=None, description="Index of variation in flag's list"
    )
    match_detail: MatchDetail | None = Field(
        default=None, description="Detailed match information"
    )
    default_value: Any = Field(description="The default value passed by caller")
    timestamp: str = Field(description="Evaluation timestamp (ISO 8601)")
    flag_version: str | None = Field(default=None, description="Flag config version")
    config_version: str | None = Field(default=None, description="Overall config version")

    @property
    def is_default(self) -> bool:
        """Check if the default value was returned."""
        return self.reason in (
            EvaluationReason.DEFAULT,
            EvaluationReason.DISABLED,
            EvaluationReason.ERROR,
            EvaluationReason.FLAG_NOT_FOUND,
            EvaluationReason.OFFLINE,
        )

    @property
    def matched_rule(self) -> RuleMatch | None:
        """Get rule match details if a rule matched."""
        if self.match_detail:
            return self.match_detail.rule_match
        return None

    @property
    def matched_segment(self) -> SegmentMatch | None:
        """Get segment match details if a segment matched."""
        if self.match_detail:
            return self.match_detail.segment_match
        return None
