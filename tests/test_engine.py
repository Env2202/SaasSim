"""Tests for flag engine."""

import pytest

from saassim.engine import (
    EvaluationReason,
    FlagEngine,
    MatchDetail,
    RuleMatch,
    SegmentMatch,
)
from saassim.models import (
    Environment,
    Flag,
    FlagConfig,
    Operator,
    RolloutStrategy,
    Rule,
    RuleCondition,
    Segment,
    SegmentRule,
    Variation,
)


@pytest.fixture
def simple_config() -> FlagConfig:
    """Create a simple flag configuration."""
    return FlagConfig(
        project="test-app",
        flags={
            "simple-bool": Flag(
                key="simple-bool",
                name="Simple Boolean",
                enabled=True,
                default_variation=True,
            ),
            "disabled-flag": Flag(
                key="disabled-flag",
                name="Disabled Flag",
                enabled=False,
                default_variation=True,
            ),
            "with-rule": Flag(
                key="with-rule",
                name="Flag With Rule",
                enabled=True,
                rules=[
                    Rule(
                        name="US users",
                        conditions=[
                            RuleCondition(
                                attribute="country",
                                operator=Operator.EQ,
                                value="US",
                            )
                        ],
                        variation=True,
                    )
                ],
                default_variation=False,
            ),
            "with-segment": Flag(
                key="with-segment",
                name="Flag With Segment",
                enabled=True,
                rules=[
                    Rule(
                        name="Beta users",
                        segment="beta-users",
                        variation=True,
                    )
                ],
                default_variation=False,
            ),
            "with-rollout": Flag(
                key="with-rollout",
                name="Flag With Rollout",
                enabled=True,
                variations=[
                    Variation(value=True, weight=100),
                    Variation(value=False, weight=0),
                ],
                rollout=RolloutStrategy(percentage=50, bucket_by="user_id"),
                default_variation=False,
            ),
            "string-flag": Flag(
                key="string-flag",
                name="String Flag",
                enabled=True,
                variations=[
                    Variation(value="blue", weight=50),
                    Variation(value="green", weight=50),
                ],
                default_variation="blue",
            ),
            "number-flag": Flag(
                key="number-flag",
                name="Number Flag",
                enabled=True,
                variations=[
                    Variation(value=100, weight=50),
                    Variation(value=500, weight=50),
                ],
                default_variation=100,
            ),
        },
        segments={
            "beta-users": Segment(
                key="beta-users",
                name="Beta Users",
                rules=[
                    SegmentRule(attribute="beta", operator=Operator.IS_TRUE)
                ],
            ),
            "enterprise": Segment(
                key="enterprise",
                name="Enterprise",
                rules=[
                    SegmentRule(attribute="plan", operator=Operator.EQ, value="enterprise"),
                    SegmentRule(attribute="company_size", operator=Operator.GTE, value=100),
                ],
                match_all=True,
            ),
        },
        environments={
            "production": Environment(
                key="production",
                name="Production",
                flag_overrides={
                    "simple-bool": {"enabled": False},
                },
            ),
        },
    )


class TestFlagEngine:
    """Tests for FlagEngine."""

    def test_evaluate_simple_flag(self, simple_config: FlagConfig) -> None:
        """Test evaluating a simple boolean flag."""
        engine = FlagEngine(simple_config)
        user = {"user_id": "123"}

        result = engine.evaluate("simple-bool", user, default=False)

        assert result.value is True
        assert result.reason == EvaluationReason.DEFAULT
        assert result.flag_key == "simple-bool"

    def test_evaluate_disabled_flag(self, simple_config: FlagConfig) -> None:
        """Test evaluating a disabled flag."""
        engine = FlagEngine(simple_config)
        user = {"user_id": "123"}

        result = engine.evaluate("disabled-flag", user, default=False)

        assert result.value is False  # Returns default
        assert result.reason == EvaluationReason.DISABLED

    def test_evaluate_nonexistent_flag(self, simple_config: FlagConfig) -> None:
        """Test evaluating a flag that doesn't exist."""
        engine = FlagEngine(simple_config)
        user = {"user_id": "123"}

        result = engine.evaluate("nonexistent", user, default="fallback")

        assert result.value == "fallback"
        assert result.reason == EvaluationReason.FLAG_NOT_FOUND

    def test_evaluate_rule_match(self, simple_config: FlagConfig) -> None:
        """Test evaluating a flag with matching rule."""
        engine = FlagEngine(simple_config)
        user = {"user_id": "123", "country": "US"}

        result = engine.evaluate("with-rule", user, default=False)

        assert result.value is True
        assert result.reason == EvaluationReason.RULE_MATCH
        assert result.matched_rule is not None
        assert result.matched_rule.rule_name == "US users"
        assert result.matched_rule.rule_index == 0

    def test_evaluate_rule_no_match(self, simple_config: FlagConfig) -> None:
        """Test evaluating a flag with non-matching rule."""
        engine = FlagEngine(simple_config)
        user = {"user_id": "123", "country": "UK"}

        result = engine.evaluate("with-rule", user, default=False)

        assert result.value is False  # Default variation
        assert result.reason == EvaluationReason.DEFAULT

    def test_evaluate_segment_match(self, simple_config: FlagConfig) -> None:
        """Test evaluating a flag with matching segment."""
        engine = FlagEngine(simple_config)
        user = {"user_id": "123", "beta": True}

        result = engine.evaluate("with-segment", user, default=False)

        assert result.value is True
        assert result.reason == EvaluationReason.SEGMENT_MATCH
        assert result.matched_segment is not None
        assert result.matched_segment.segment_key == "beta-users"

    def test_evaluate_segment_no_match(self, simple_config: FlagConfig) -> None:
        """Test evaluating a flag with non-matching segment."""
        engine = FlagEngine(simple_config)
        user = {"user_id": "123", "beta": False}

        result = engine.evaluate("with-segment", user, default=False)

        assert result.value is False
        assert result.reason == EvaluationReason.DEFAULT

    def test_evaluate_rollout(self, simple_config: FlagConfig) -> None:
        """Test evaluating a flag with rollout."""
        engine = FlagEngine(simple_config)

        # User that should be in rollout
        user = {"user_id": "user-in-rollout"}
        result = engine.evaluate("with-rollout", user, default=False)

        # Check that we get a valid result
        assert result.flag_key == "with-rollout"
        assert result.value in [True, False]

    def test_environment_overrides(self, simple_config: FlagConfig) -> None:
        """Test environment overrides."""
        engine = FlagEngine(simple_config, environment="production")
        user = {"user_id": "123"}

        result = engine.evaluate("simple-bool", user, default=False)

        # Flag is disabled in production override
        assert result.value is False
        assert result.reason == EvaluationReason.DISABLED

    def test_evaluate_all(self, simple_config: FlagConfig) -> None:
        """Test evaluating all flags."""
        engine = FlagEngine(simple_config)
        user = {"user_id": "123", "country": "US", "beta": True}

        results = engine.evaluate_all(user)

        assert "simple-bool" in results
        assert "with-rule" in results
        assert results["simple-bool"].value is True
        assert results["with-rule"].value is True  # Rule matched

    def test_is_user_in_segment(self, simple_config: FlagConfig) -> None:
        """Test checking if user is in segment."""
        engine = FlagEngine(simple_config)

        # User in beta segment
        assert engine.is_user_in_segment("beta-users", {"beta": True})
        assert not engine.is_user_in_segment("beta-users", {"beta": False})

        # User in enterprise segment (match_all)
        assert engine.is_user_in_segment(
            "enterprise",
            {"plan": "enterprise", "company_size": 100}
        )
        assert not engine.is_user_in_segment(
            "enterprise",
            {"plan": "enterprise", "company_size": 50}  # company_size too small
        )

    def test_is_user_in_nonexistent_segment(self, simple_config: FlagConfig) -> None:
        """Test checking if user is in nonexistent segment."""
        engine = FlagEngine(simple_config)
        assert not engine.is_user_in_segment("nonexistent", {"user_id": "123"})


class TestOperators:
    """Tests for operator evaluation."""

    @pytest.fixture
    def operator_config(self) -> FlagConfig:
        """Create a config with various operator tests."""
        return FlagConfig(
            project="operator-test",
            flags={
                "eq-test": Flag(
                    key="eq-test",
                    name="Equals Test",
                    enabled=True,
                    rules=[
                        Rule(
                            name="equals",
                            conditions=[
                                RuleCondition(attribute="value", operator=Operator.EQ, value=42)
                            ],
                            variation=True,
                        )
                    ],
                    default_variation=False,
                ),
                "in-test": Flag(
                    key="in-test",
                    name="In Test",
                    enabled=True,
                    rules=[
                        Rule(
                            name="in list",
                            conditions=[
                                RuleCondition(
                                    attribute="country",
                                    operator=Operator.IN,
                                    value=["US", "CA", "UK"],
                                )
                            ],
                            variation=True,
                        )
                    ],
                    default_variation=False,
                ),
                "gt-test": Flag(
                    key="gt-test",
                    name="Greater Than Test",
                    enabled=True,
                    rules=[
                        Rule(
                            name="greater than",
                            conditions=[
                                RuleCondition(attribute="age", operator=Operator.GT, value=18)
                            ],
                            variation=True,
                        )
                    ],
                    default_variation=False,
                ),
                "contains-test": Flag(
                    key="contains-test",
                    name="Contains Test",
                    enabled=True,
                    rules=[
                        Rule(
                            name="contains",
                            conditions=[
                                RuleCondition(
                                    attribute="email",
                                    operator=Operator.CONTAINS,
                                    value="@",
                                )
                            ],
                            variation=True,
                        )
                    ],
                    default_variation=False,
                ),
                "starts-with-test": Flag(
                    key="starts-with-test",
                    name="Starts With Test",
                    enabled=True,
                    rules=[
                        Rule(
                            name="starts with",
                            conditions=[
                                RuleCondition(
                                    attribute="name",
                                    operator=Operator.STARTS_WITH,
                                    value="Dr.",
                                )
                            ],
                            variation=True,
                        )
                    ],
                    default_variation=False,
                ),
                "ends-with-test": Flag(
                    key="ends-with-test",
                    name="Ends With Test",
                    enabled=True,
                    rules=[
                        Rule(
                            name="ends with",
                            conditions=[
                                RuleCondition(
                                    attribute="email",
                                    operator=Operator.ENDS_WITH,
                                    value="@company.com",
                                )
                            ],
                            variation=True,
                        )
                    ],
                    default_variation=False,
                ),
                "matches-test": Flag(
                    key="matches-test",
                    name="Regex Match Test",
                    enabled=True,
                    rules=[
                        Rule(
                            name="regex",
                            conditions=[
                                RuleCondition(
                                    attribute="phone",
                                    operator=Operator.MATCHES,
                                    value=r"^\d{10}$",
                                )
                            ],
                            variation=True,
                        )
                    ],
                    default_variation=False,
                ),
                "is-true-test": Flag(
                    key="is-true-test",
                    name="Is True Test",
                    enabled=True,
                    rules=[
                        Rule(
                            name="is true",
                            conditions=[
                                RuleCondition(attribute="beta", operator=Operator.IS_TRUE)
                            ],
                            variation=True,
                        )
                    ],
                    default_variation=False,
                ),
                "is-null-test": Flag(
                    key="is-null-test",
                    name="Is Null Test",
                    enabled=True,
                    rules=[
                        Rule(
                            name="is null",
                            conditions=[
                                RuleCondition(attribute="deleted_at", operator=Operator.IS_NULL)
                            ],
                            variation=True,
                        )
                    ],
                    default_variation=False,
                ),
            },
        )

    def test_eq_operator(self, operator_config: FlagConfig) -> None:
        """Test equals operator."""
        engine = FlagEngine(operator_config)

        assert engine.evaluate("eq-test", {"value": 42}, False).value is True
        assert engine.evaluate("eq-test", {"value": 41}, False).value is False

    def test_in_operator(self, operator_config: FlagConfig) -> None:
        """Test in operator."""
        engine = FlagEngine(operator_config)

        assert engine.evaluate("in-test", {"country": "US"}, False).value is True
        assert engine.evaluate("in-test", {"country": "FR"}, False).value is False

    def test_gt_operator(self, operator_config: FlagConfig) -> None:
        """Test greater than operator."""
        engine = FlagEngine(operator_config)

        assert engine.evaluate("gt-test", {"age": 25}, False).value is True
        assert engine.evaluate("gt-test", {"age": 18}, False).value is False
        assert engine.evaluate("gt-test", {"age": 10}, False).value is False

    def test_contains_operator(self, operator_config: FlagConfig) -> None:
        """Test contains operator."""
        engine = FlagEngine(operator_config)

        assert engine.evaluate(
            "contains-test", {"email": "user@example.com"}, False
        ).value is True
        assert engine.evaluate(
            "contains-test", {"email": "user.example.com"}, False
        ).value is False

    def test_starts_with_operator(self, operator_config: FlagConfig) -> None:
        """Test starts with operator."""
        engine = FlagEngine(operator_config)

        assert engine.evaluate(
            "starts-with-test", {"name": "Dr. Smith"}, False
        ).value is True
        assert engine.evaluate(
            "starts-with-test", {"name": "Mr. Smith"}, False
        ).value is False

    def test_ends_with_operator(self, operator_config: FlagConfig) -> None:
        """Test ends with operator."""
        engine = FlagEngine(operator_config)

        assert engine.evaluate(
            "ends-with-test", {"email": "user@company.com"}, False
        ).value is True
        assert engine.evaluate(
            "ends-with-test", {"email": "user@other.com"}, False
        ).value is False

    def test_matches_operator(self, operator_config: FlagConfig) -> None:
        """Test regex match operator."""
        engine = FlagEngine(operator_config)

        assert engine.evaluate(
            "matches-test", {"phone": "1234567890"}, False
        ).value is True
        assert engine.evaluate(
            "matches-test", {"phone": "123-456-7890"}, False
        ).value is False

    def test_is_true_operator(self, operator_config: FlagConfig) -> None:
        """Test is_true operator."""
        engine = FlagEngine(operator_config)

        assert engine.evaluate("is-true-test", {"beta": True}, False).value is True
        assert engine.evaluate("is-true-test", {"beta": False}, False).value is False

    def test_is_null_operator(self, operator_config: FlagConfig) -> None:
        """Test is_null operator."""
        engine = FlagEngine(operator_config)

        assert engine.evaluate("is-null-test", {"deleted_at": None}, False).value is True
        assert engine.evaluate(
            "is-null-test", {"deleted_at": "2024-01-01"}, False
        ).value is False


class TestEvaluationResult:
    """Tests for EvaluationResult."""

    def test_is_default_property(self, simple_config: FlagConfig) -> None:
        """Test is_default property."""
        engine = FlagEngine(simple_config)
        user = {"user_id": "123"}

        # FLAG_NOT_FOUND is default
        result = engine.evaluate("nonexistent", user, default="test")
        assert result.is_default is True

        # DISABLED is default
        result = engine.evaluate("disabled-flag", user, default=False)
        assert result.is_default is True

        # RULE_MATCH is not default
        result = engine.evaluate("with-rule", {"country": "US"}, default=False)
        assert result.is_default is False

    def test_matched_rule_property(self, simple_config: FlagConfig) -> None:
        """Test matched_rule property."""
        engine = FlagEngine(simple_config)

        result = engine.evaluate("with-rule", {"country": "US"}, default=False)
        assert result.matched_rule is not None
        assert result.matched_rule.rule_name == "US users"

    def test_matched_segment_property(self, simple_config: FlagConfig) -> None:
        """Test matched_segment property."""
        engine = FlagEngine(simple_config)

        result = engine.evaluate("with-segment", {"beta": True}, default=False)
        assert result.matched_segment is not None
        assert result.matched_segment.segment_key == "beta-users"


class TestRollout:
    """Tests for rollout functionality."""

    @pytest.fixture
    def rollout_config(self) -> FlagConfig:
        """Create a config with rollout flags."""
        return FlagConfig(
            project="rollout-test",
            flags={
                "rollout-100": Flag(
                    key="rollout-100",
                    name="100% Rollout",
                    enabled=True,
                    variations=[Variation(value=True)],
                    rollout=RolloutStrategy(percentage=100, bucket_by="user_id"),
                    default_variation=False,
                ),
                "rollout-0": Flag(
                    key="rollout-0",
                    name="0% Rollout",
                    enabled=True,
                    variations=[Variation(value=True)],
                    rollout=RolloutStrategy(percentage=0, bucket_by="user_id"),
                    default_variation=False,
                ),
                "rollout-50": Flag(
                    key="rollout-50",
                    name="50% Rollout",
                    enabled=True,
                    variations=[Variation(value=True)],
                    rollout=RolloutStrategy(percentage=50, bucket_by="user_id"),
                    default_variation=False,
                ),
            },
        )

    def test_100_percent_rollout(self, rollout_config: FlagConfig) -> None:
        """Test 100% rollout includes all users."""
        engine = FlagEngine(rollout_config)

        # Multiple users should all be included
        for user_id in ["user1", "user2", "user3", "user4", "user5"]:
            result = engine.evaluate("rollout-100", {"user_id": user_id}, default=False)
            assert result.value is True
            assert result.reason == EvaluationReason.ROLLOUT

    def test_0_percent_rollout(self, rollout_config: FlagConfig) -> None:
        """Test 0% rollout excludes all users."""
        engine = FlagEngine(rollout_config)

        # Multiple users should all be excluded
        for user_id in ["user1", "user2", "user3", "user4", "user5"]:
            result = engine.evaluate("rollout-0", {"user_id": user_id}, default=False)
            assert result.value is False
            assert result.reason == EvaluationReason.DEFAULT

    def test_consistent_bucketing(self, rollout_config: FlagConfig) -> None:
        """Test that bucketing is consistent for same user."""
        engine = FlagEngine(rollout_config)

        user = {"user_id": "consistent-user-123"}

        # Same user should get same result every time
        results = [engine.evaluate("rollout-50", user, default=False) for _ in range(10)]
        values = [r.value for r in results]
        assert len(set(values)) == 1  # All same value

    def test_bucket_value_in_range(self, rollout_config: FlagConfig) -> None:
        """Test that bucket value is in valid range."""
        engine = FlagEngine(rollout_config)

        for user_id in ["user1", "user2", "user3"]:
            result = engine.evaluate("rollout-50", {"user_id": user_id}, default=False)
            if result.match_detail:
                assert result.match_detail.bucket_value is not None
                assert 0 <= result.match_detail.bucket_value <= 100


class TestSegmentEvaluation:
    """Tests for segment evaluation."""

    @pytest.fixture
    def segment_config(self) -> FlagConfig:
        """Create a config with complex segments."""
        return FlagConfig(
            project="segment-test",
            flags={
                "segment-flag": Flag(
                    key="segment-flag",
                    name="Segment Flag",
                    enabled=True,
                    rules=[
                        Rule(name="Enterprise", segment="enterprise", variation=True),
                    ],
                    default_variation=False,
                ),
            },
            segments={
                "enterprise": Segment(
                    key="enterprise",
                    name="Enterprise",
                    rules=[
                        SegmentRule(attribute="plan", operator=Operator.IN, value=["enterprise", "business"]),
                        SegmentRule(attribute="company_size", operator=Operator.GTE, value=100),
                    ],
                    match_all=True,
                ),
                "any-premium": Segment(
                    key="any-premium",
                    name="Any Premium",
                    rules=[
                        SegmentRule(attribute="plan", operator=Operator.EQ, value="enterprise"),
                        SegmentRule(attribute="plan", operator=Operator.EQ, value="premium"),
                    ],
                    match_all=False,  # OR logic
                ),
            },
        )

    def test_match_all_segment(self, segment_config: FlagConfig) -> None:
        """Test segment with match_all=True."""
        engine = FlagEngine(segment_config)

        # Both conditions met
        assert engine.is_user_in_segment(
            "enterprise",
            {"plan": "enterprise", "company_size": 100}
        )
        assert engine.is_user_in_segment(
            "enterprise",
            {"plan": "business", "company_size": 200}
        )

        # Only one condition met
        assert not engine.is_user_in_segment(
            "enterprise",
            {"plan": "enterprise", "company_size": 50}  # company_size too small
        )

    def test_match_any_segment(self, segment_config: FlagConfig) -> None:
        """Test segment with match_all=False (OR logic)."""
        engine = FlagEngine(segment_config)

        # Either condition met
        assert engine.is_user_in_segment("any-premium", {"plan": "enterprise"})
        assert engine.is_user_in_segment("any-premium", {"plan": "premium"})

        # Neither condition met
        assert not engine.is_user_in_segment("any-premium", {"plan": "free"})
