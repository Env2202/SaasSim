"""Tests for configuration models."""

import pytest
from pydantic import ValidationError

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
    VariationType,
)


class TestVariation:
    """Tests for Variation model."""

    def test_simple_boolean_variation(self) -> None:
        """Test creating a simple boolean variation."""
        var = Variation(value=True)
        assert var.value is True
        assert var.weight == 100
        assert var.description is None

    def test_weighted_variation(self) -> None:
        """Test creating a weighted variation."""
        var = Variation(value="blue", weight=50, description="Blue theme")
        assert var.value == "blue"
        assert var.weight == 50
        assert var.description == "Blue theme"

    def test_invalid_weight(self) -> None:
        """Test that invalid weights are rejected."""
        with pytest.raises(ValidationError):
            Variation(value=True, weight=101)
        with pytest.raises(ValidationError):
            Variation(value=True, weight=-1)


class TestRolloutStrategy:
    """Tests for RolloutStrategy model."""

    def test_default_rollout(self) -> None:
        """Test default rollout strategy."""
        rollout = RolloutStrategy()
        assert rollout.percentage == 100
        assert rollout.bucket_by == "user_id"
        assert rollout.seed is None

    def test_custom_rollout(self) -> None:
        """Test custom rollout strategy."""
        rollout = RolloutStrategy(percentage=50, bucket_by="email", seed=12345)
        assert rollout.percentage == 50
        assert rollout.bucket_by == "email"
        assert rollout.seed == 12345


class TestRuleCondition:
    """Tests for RuleCondition model."""

    def test_eq_condition(self) -> None:
        """Test equals condition."""
        cond = RuleCondition(attribute="country", operator=Operator.EQ, value="US")
        assert cond.attribute == "country"
        assert cond.operator == Operator.EQ
        assert cond.value == "US"

    def test_in_condition(self) -> None:
        """Test 'in' condition with list."""
        cond = RuleCondition(
            attribute="country",
            operator=Operator.IN,
            value=["US", "CA", "UK"],
        )
        assert cond.value == ["US", "CA", "UK"]

    def test_is_true_condition(self) -> None:
        """Test is_true condition (no value needed)."""
        cond = RuleCondition(attribute="beta", operator=Operator.IS_TRUE)
        assert cond.value is None


class TestRule:
    """Tests for Rule model."""

    def test_rule_with_conditions(self) -> None:
        """Test rule with conditions."""
        rule = Rule(
            name="US users",
            conditions=[
                RuleCondition(attribute="country", operator=Operator.EQ, value="US")
            ],
            variation=True,
        )
        assert rule.name == "US users"
        assert len(rule.conditions) == 1
        assert rule.variation is True
        assert rule.segment is None
        assert rule.enabled is True

    def test_rule_with_segment(self) -> None:
        """Test rule with segment reference."""
        rule = Rule(name="Beta users", segment="beta-users", variation=True)
        assert rule.segment == "beta-users"
        assert len(rule.conditions) == 0


class TestFlag:
    """Tests for Flag model."""

    def test_simple_flag(self) -> None:
        """Test creating a simple boolean flag."""
        flag = Flag(key="new-feature", name="New Feature")
        assert flag.key == "new-feature"
        assert flag.name == "New Feature"
        assert flag.enabled is True
        assert flag.variation_type == VariationType.BOOLEAN
        assert len(flag.variations) == 2
        assert flag.default_variation is False

    def test_multivariate_flag(self) -> None:
        """Test creating a multi-variate flag."""
        flag = Flag(
            key="button-color",
            name="Button Color",
            variation_type=VariationType.STRING,
            variations=[
                Variation(value="blue", weight=50),
                Variation(value="green", weight=30),
                Variation(value="red", weight=20),
            ],
            default_variation="blue",
        )
        assert flag.variation_type == VariationType.STRING
        assert len(flag.variations) == 3
        assert flag.default_variation == "blue"

    def test_flag_with_rules(self) -> None:
        """Test flag with targeting rules."""
        flag = Flag(
            key="premium-feature",
            name="Premium Feature",
            rules=[
                Rule(name="Beta users", segment="beta-users", variation=True)
            ],
        )
        assert len(flag.rules) == 1

    def test_flag_with_tags(self) -> None:
        """Test flag with tags."""
        flag = Flag(
            key="new-dashboard",
            name="New Dashboard",
            tags=["dashboard", "redesign"],
        )
        assert flag.tags == ["dashboard", "redesign"]

    def test_invalid_key(self) -> None:
        """Test that invalid keys are rejected."""
        with pytest.raises(ValidationError):
            Flag(key="", name="Invalid")
        with pytest.raises(ValidationError):
            Flag(key="invalid key!", name="Invalid")

    def test_valid_key_with_special_chars(self) -> None:
        """Test that hyphens and underscores are allowed in keys."""
        flag1 = Flag(key="my-feature", name="My Feature")
        assert flag1.key == "my-feature"
        flag2 = Flag(key="my_feature", name="My Feature")
        assert flag2.key == "my_feature"


class TestSegmentRule:
    """Tests for SegmentRule model."""

    def test_segment_rule(self) -> None:
        """Test creating a segment rule."""
        rule = SegmentRule(
            attribute="email",
            operator=Operator.ENDS_WITH,
            value="@company.com",
        )
        assert rule.attribute == "email"
        assert rule.negate is False

    def test_negated_rule(self) -> None:
        """Test negated segment rule."""
        rule = SegmentRule(
            attribute="email",
            operator=Operator.ENDS_WITH,
            value="@company.com",
            negate=True,
        )
        assert rule.negate is True


class TestSegment:
    """Tests for Segment model."""

    def test_simple_segment(self) -> None:
        """Test creating a simple segment."""
        segment = Segment(
            key="beta-users",
            name="Beta Users",
            rules=[
                SegmentRule(attribute="beta", operator=Operator.IS_TRUE)
            ],
        )
        assert segment.key == "beta-users"
        assert segment.name == "Beta Users"
        assert len(segment.rules) == 1
        assert segment.match_all is False

    def test_segment_with_match_all(self) -> None:
        """Test segment with match_all=True."""
        segment = Segment(
            key="enterprise",
            name="Enterprise",
            rules=[
                SegmentRule(attribute="plan", operator=Operator.EQ, value="enterprise"),
                SegmentRule(attribute="company_size", operator=Operator.GTE, value=100),
            ],
            match_all=True,
        )
        assert segment.match_all is True


class TestEnvironment:
    """Tests for Environment model."""

    def test_simple_environment(self) -> None:
        """Test creating a simple environment."""
        env = Environment(key="production", name="Production")
        assert env.key == "production"
        assert env.name == "Production"
        assert env.enabled is True
        assert env.flag_overrides == {}

    def test_environment_with_overrides(self) -> None:
        """Test environment with flag overrides."""
        env = Environment(
            key="production",
            name="Production",
            flag_overrides={
                "new-feature": {"enabled": False},
            },
        )
        assert env.flag_overrides["new-feature"]["enabled"] is False


class TestFlagConfig:
    """Tests for FlagConfig model."""

    def test_empty_config(self) -> None:
        """Test creating an empty configuration."""
        config = FlagConfig(project="my-app")
        assert config.project == "my-app"
        assert config.version == "1.0"
        assert config.flags == {}
        assert config.segments == {}
        assert config.environments == {}

    def test_config_with_flags(self) -> None:
        """Test configuration with flags."""
        config = FlagConfig(
            project="my-app",
            flags={
                "new-feature": Flag(key="new-feature", name="New Feature"),
            },
        )
        assert "new-feature" in config.flags

    def test_complete_config(self) -> None:
        """Test a complete configuration."""
        config = FlagConfig(
            project="my-app",
            flags={
                "new-feature": Flag(
                    key="new-feature",
                    name="New Feature",
                    rules=[
                        Rule(name="Beta", segment="beta-users", variation=True)
                    ],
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
            },
            environments={
                "production": Environment(key="production", name="Production"),
            },
            metadata={"created_by": "test"},
        )
        assert config.project == "my-app"
        assert len(config.flags) == 1
        assert len(config.segments) == 1
        assert len(config.environments) == 1
        assert config.metadata["created_by"] == "test"

    def test_model_dump(self) -> None:
        """Test serializing configuration to dict."""
        config = FlagConfig(
            project="my-app",
            flags={
                "new-feature": Flag(key="new-feature", name="New Feature"),
            },
        )
        data = config.model_dump()
        assert data["project"] == "my-app"
        assert "new-feature" in data["flags"]

    def test_model_json(self) -> None:
        """Test serializing configuration to JSON."""
        config = FlagConfig(
            project="my-app",
            flags={
                "new-feature": Flag(key="new-feature", name="New Feature"),
            },
        )
        json_str = config.model_dump_json()
        assert '"project":"my-app"' in json_str
        assert '"new-feature"' in json_str


class TestOperator:
    """Tests for Operator enum."""

    def test_all_operators_exist(self) -> None:
        """Test that all expected operators exist."""
        assert Operator.EQ.value == "eq"
        assert Operator.NE.value == "ne"
        assert Operator.GT.value == "gt"
        assert Operator.GTE.value == "gte"
        assert Operator.LT.value == "lt"
        assert Operator.LTE.value == "lte"
        assert Operator.CONTAINS.value == "contains"
        assert Operator.STARTS_WITH.value == "starts_with"
        assert Operator.ENDS_WITH.value == "ends_with"
        assert Operator.MATCHES.value == "matches"
        assert Operator.IN.value == "in"
        assert Operator.NOT_IN.value == "not_in"
        assert Operator.IS_TRUE.value == "is_true"
        assert Operator.IS_FALSE.value == "is_false"
        assert Operator.IS_NULL.value == "is_null"
        assert Operator.IS_NOT_NULL.value == "is_not_null"


class TestVariationType:
    """Tests for VariationType enum."""

    def test_all_types_exist(self) -> None:
        """Test that all variation types exist."""
        assert VariationType.BOOLEAN.value == "boolean"
        assert VariationType.STRING.value == "string"
        assert VariationType.NUMBER.value == "number"
        assert VariationType.JSON.value == "json"
