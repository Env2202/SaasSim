"""Tests for feature flag client."""

import pytest

from saassim.engine import (
    EvaluationReason,
    EvaluationResult,
    FeatureFlagClient,
    create_client,
)
from saassim.models import (
    Environment,
    Flag,
    FlagConfig,
    Operator,
    Rule,
    RuleCondition,
    Segment,
    SegmentRule,
    Variation,
)


@pytest.fixture
def client_config() -> FlagConfig:
    """Create a configuration for client tests."""
    return FlagConfig(
        project="client-test",
        flags={
            "bool-flag": Flag(
                key="bool-flag",
                name="Boolean Flag",
                enabled=True,
                default_variation=True,
            ),
            "disabled-bool": Flag(
                key="disabled-bool",
                name="Disabled Boolean",
                enabled=False,
                default_variation=True,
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
            "float-flag": Flag(
                key="float-flag",
                name="Float Flag",
                enabled=True,
                variations=[
                    Variation(value=0.5, weight=50),
                    Variation(value=0.75, weight=50),
                ],
                default_variation=0.5,
            ),
            "json-flag": Flag(
                key="json-flag",
                name="JSON Flag",
                enabled=True,
                variations=[
                    Variation(value={"theme": "dark", "size": 10}, weight=50),
                    Variation(value={"theme": "light", "size": 20}, weight=50),
                ],
                default_variation={"theme": "dark", "size": 10},
            ),
            "list-flag": Flag(
                key="list-flag",
                name="List Flag",
                enabled=True,
                variations=[
                    Variation(value=["a", "b", "c"], weight=50),
                    Variation(value=["x", "y", "z"], weight=50),
                ],
                default_variation=["a", "b", "c"],
            ),
            "rule-flag": Flag(
                key="rule-flag",
                name="Rule Flag",
                enabled=True,
                rules=[
                    Rule(
                        name="Premium users",
                        conditions=[
                            RuleCondition(attribute="plan", operator=Operator.EQ, value="premium")
                        ],
                        variation="premium-value",
                    )
                ],
                default_variation="default-value",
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
            "production": Environment(
                key="production",
                name="Production",
                flag_overrides={
                    "bool-flag": {"enabled": False},
                },
            ),
        },
    )


class TestFeatureFlagClient:
    """Tests for FeatureFlagClient."""

    def test_client_creation(self, client_config: FlagConfig) -> None:
        """Test creating a client."""
        client = FeatureFlagClient(client_config)

        assert client.environment is None
        assert client.engine is not None

    def test_client_with_environment(self, client_config: FlagConfig) -> None:
        """Test creating a client with environment."""
        client = FeatureFlagClient(client_config, environment="production")

        assert client.environment == "production"

    def test_bool_method(self, client_config: FlagConfig) -> None:
        """Test bool_variation method."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        assert client.bool_variation("bool-flag", user, default=False) is True
        assert client.bool_variation("disabled-bool", user, default=False) is False
        assert client.bool_variation("nonexistent", user, default=True) is True

    def test_string_method(self, client_config: FlagConfig) -> None:
        """Test string method."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        assert client.string("string-flag", user, default="red") == "blue"
        assert client.string("nonexistent", user, default="red") == "red"

    def test_int_method(self, client_config: FlagConfig) -> None:
        """Test int method."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        assert client.int("number-flag", user, default=0) == 100
        assert client.int("nonexistent", user, default=999) == 999

    def test_float_method(self, client_config: FlagConfig) -> None:
        """Test float method."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        assert client.float("float-flag", user, default=0.0) == 0.5
        assert client.float("nonexistent", user, default=0.99) == 0.99

    def test_json_method_dict(self, client_config: FlagConfig) -> None:
        """Test json method with dict."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        result = client.json("json-flag", user, default={})
        assert isinstance(result, dict)
        assert "theme" in result

    def test_json_method_list(self, client_config: FlagConfig) -> None:
        """Test json method with list."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        result = client.json("list-flag", user, default=[])
        assert isinstance(result, list)
        assert len(result) == 3

    def test_variation_method(self, client_config: FlagConfig) -> None:
        """Test generic variation method."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        # Returns bool
        bool_val = client.variation("bool-flag", user, False)
        assert isinstance(bool_val, bool)

        # Returns str
        str_val = client.variation("string-flag", user, "red")
        assert isinstance(str_val, str)

        # Returns int
        int_val = client.variation("number-flag", user, 0)
        assert isinstance(int_val, int)

        # Returns dict
        dict_val = client.variation("json-flag", user, {})
        assert isinstance(dict_val, dict)

    def test_evaluate_method(self, client_config: FlagConfig) -> None:
        """Test evaluate method returns full result."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        result = client.evaluate("bool-flag", user, default=False)

        assert isinstance(result, EvaluationResult)
        assert result.value is True
        assert result.reason == EvaluationReason.DEFAULT
        assert result.flag_key == "bool-flag"

    def test_evaluate_with_rule_match(self, client_config: FlagConfig) -> None:
        """Test evaluate with rule match."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123", "plan": "premium"}

        result = client.evaluate("rule-flag", user, default="fallback")

        assert result.value == "premium-value"
        assert result.reason == EvaluationReason.RULE_MATCH
        assert result.matched_rule is not None
        assert result.matched_rule.rule_name == "Premium users"

    def test_is_enabled_method(self, client_config: FlagConfig) -> None:
        """Test is_enabled convenience method."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        assert client.is_enabled("bool-flag", user) is True
        assert client.is_enabled("disabled-bool", user) is False

    def test_evaluate_all_method(self, client_config: FlagConfig) -> None:
        """Test evaluate_all method."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        results = client.evaluate_all(user)

        assert isinstance(results, dict)
        assert "bool-flag" in results
        assert "string-flag" in results
        assert isinstance(results["bool-flag"], EvaluationResult)

    def test_all_flags_method(self, client_config: FlagConfig) -> None:
        """Test all_flags method."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        flags = client.all_flags(user)

        assert isinstance(flags, dict)
        assert flags["bool-flag"] is True
        assert flags["string-flag"] == "blue"
        assert flags["number-flag"] == 100

    def test_get_flag_keys(self, client_config: FlagConfig) -> None:
        """Test get_flag_keys method."""
        client = FeatureFlagClient(client_config)

        keys = client.get_flag_keys()

        assert "bool-flag" in keys
        assert "string-flag" in keys
        assert "number-flag" in keys

    def test_get_segment_keys(self, client_config: FlagConfig) -> None:
        """Test get_segment_keys method."""
        client = FeatureFlagClient(client_config)

        keys = client.get_segment_keys()

        assert "beta-users" in keys

    def test_is_user_in_segment(self, client_config: FlagConfig) -> None:
        """Test is_user_in_segment method."""
        client = FeatureFlagClient(client_config)

        assert client.is_user_in_segment("beta-users", {"beta": True})
        assert not client.is_user_in_segment("beta-users", {"beta": False})

    def test_environment_override(self, client_config: FlagConfig) -> None:
        """Test environment overrides."""
        client = FeatureFlagClient(client_config, environment="production")
        user = {"user_id": "123"}

        # Flag is disabled in production
        assert client.bool_variation("bool-flag", user, default=False) is False

    def test_type_conversion_bool(self, client_config: FlagConfig) -> None:
        """Test bool type conversion."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        # String flag value converted to bool
        result = client.bool_variation("string-flag", user, default=False)
        assert isinstance(result, bool)

    def test_type_conversion_string(self, client_config: FlagConfig) -> None:
        """Test string type conversion."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        # Bool flag value converted to string
        result = client.string("bool-flag", user, default="")
        assert isinstance(result, str)

    def test_type_conversion_int(self, client_config: FlagConfig) -> None:
        """Test int type conversion."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        # Float flag value converted to int
        result = client.int("float-flag", user, default=0)
        assert isinstance(result, int)


class TestCreateClient:
    """Tests for create_client factory function."""

    def test_create_client(self, client_config: FlagConfig) -> None:
        """Test create_client factory function."""
        client = create_client(client_config)

        assert isinstance(client, FeatureFlagClient)
        assert client.environment is None

    def test_create_client_with_environment(self, client_config: FlagConfig) -> None:
        """Test create_client with environment."""
        client = create_client(client_config, environment="production")

        assert client.environment == "production"


class TestClientEdgeCases:
    """Tests for edge cases."""

    def test_missing_user_attributes(self, client_config: FlagConfig) -> None:
        """Test with missing user attributes."""
        client = FeatureFlagClient(client_config)
        user = {}  # Empty user

        # Should return defaults
        assert client.bool_variation("bool-flag", user, default=False) is True
        assert client.string("string-flag", user, default="red") == "blue"

    def test_none_user_attribute(self, client_config: FlagConfig) -> None:
        """Test with None user attribute."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": None}

        # Should still work
        assert client.bool_variation("bool-flag", user, default=False) is True

    def test_complex_json_value(self, client_config: FlagConfig) -> None:
        """Test with complex JSON value."""
        client = FeatureFlagClient(client_config)
        user = {"user_id": "123"}

        result = client.json("json-flag", user, default={})
        assert "theme" in result
        assert "size" in result

    def test_default_variations(self) -> None:
        """Test that default variations work correctly."""
        config = FlagConfig(
            project="test",
            flags={
                "default-bool": Flag(
                    key="default-bool",
                    name="Default Bool",
                    enabled=True,
                    default_variation=True,
                ),
            },
        )

        client = FeatureFlagClient(config)
        user = {"user_id": "123"}

        assert client.bool_variation("default-bool", user, default=False) is True
