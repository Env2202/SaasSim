"""Feature flag client API.

This module provides a high-level client for evaluating feature flags
with type-safe methods for different variation types.

Example usage:

    from saassim.engine import FeatureFlagClient
    from saassim.models import FlagConfig

    config = FlagConfig(project="my-app")
    client = FeatureFlagClient(config)

    # Get typed variations
    enabled = client.bool_variation("new-feature", user, default=False)
    color = client.string("button-color", user, default="blue")
    limit = client.int("rate-limit", user, default=100)
    config_val = client.json("feature-config", user, default={})

    # Get detailed result
    result = client.evaluate("new-feature", user, default=False)
    print(f"Value: {result.value}, Reason: {result.reason}")
"""

from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar

from saassim.engine.engine import FlagEngine
from saassim.engine.reasoning import EvaluationResult
from saassim.models import FlagConfig

if TYPE_CHECKING:
    from saassim.audit.logger import AuditLogger

T = TypeVar("T")


class FeatureFlagClient:
    """High-level client for evaluating feature flags.

    The client provides type-safe methods for getting flag variations
    and wraps the FlagEngine with a simpler API.

    Attributes:
        engine: The underlying flag engine.
        environment: The current environment key.
        audit_logger: The audit logger (if enabled).

    Example:
        ```python
        client = FeatureFlagClient(config, environment="production")

        user = {"user_id": "123", "country": "US"}

        # Simple boolean check
        if client.bool_variation("new-feature", user, default=False):
            show_new_feature()

        # Get string variation
        theme = client.string("theme", user, default="light")

        # Get detailed evaluation
        result = client.evaluate("new-feature", user, default=False)
        print(f"Reason: {result.reason}")
        ```
    """

    def __init__(
        self,
        config: FlagConfig,
        environment: str | None = None,
        audit_logger: "AuditLogger | None" = None,
        logs_dir: str | Path | None = None,
    ) -> None:
        """Initialize the feature flag client.

        Args:
            config: Flag configuration to use.
            environment: Optional environment key for overrides.
            audit_logger: Optional pre-configured audit logger.
            logs_dir: Optional directory for audit logs. If provided and
                audit_logger is None, creates an AuditLogger automatically.
        """
        # Create audit logger if logs_dir provided
        if audit_logger is None and logs_dir is not None:
            from saassim.audit.logger import AuditLogger

            audit_logger = AuditLogger(logs_dir, project=config.project)

        self._engine = FlagEngine(config, environment, audit_logger)
        self._config = config
        self._environment = environment
        self._audit_logger = audit_logger

    @property
    def engine(self) -> FlagEngine:
        """Get the underlying flag engine."""
        return self._engine

    @property
    def environment(self) -> str | None:
        """Get the current environment."""
        return self._environment

    @property
    def audit_logger(self) -> "AuditLogger | None":
        """Get the audit logger."""
        return self._audit_logger

    def evaluate(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: T,
    ) -> EvaluationResult:
        """Evaluate a feature flag and return detailed result.

        This is the core evaluation method that returns the full
        evaluation result with reasoning metadata.

        Args:
            flag_key: The flag key to evaluate.
            user: User context with attributes for targeting.
            default: Default value if flag not found or disabled.

        Returns:
            EvaluationResult with value and reasoning metadata.

        Example:
            ```python
            result = client.evaluate("new-feature", user, default=False)
            if result.value:
                print(f"Enabled because: {result.reason}")
                if result.matched_rule:
                    print(f"Rule: {result.matched_rule.rule_name}")
            ```
        """
        return self._engine.evaluate(flag_key, user, default)

    def bool_variation(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: bool = False,
    ) -> bool:
        """Evaluate a boolean feature flag.

        Args:
            flag_key: The flag key to evaluate.
            user: User context with attributes for targeting.
            default: Default value if flag not found or disabled.

        Returns:
            Boolean flag value.

        Example:
            ```python
            if client.bool_variation("new-feature", user, default=False):
                show_new_feature()
            ```
        """
        result = self._engine.evaluate(flag_key, user, default)

        # Convert to bool if not already
        value = result.value
        if isinstance(value, bool):
            return value
        return bool(value)

    def string(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: str = "",
    ) -> str:
        """Evaluate a string feature flag.

        Args:
            flag_key: The flag key to evaluate.
            user: User context with attributes for targeting.
            default: Default value if flag not found or disabled.

        Returns:
            String flag value.

        Example:
            ```python
            theme = client.string("theme", user, default="light")
            button_color = client.string("button-color", user, default="blue")
            ```
        """
        result = self._engine.evaluate(flag_key, user, default)

        value = result.value
        if isinstance(value, str):
            return value
        # Convert to string if not already
        return str(value) if value is not None else default

    def int(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: int = 0,
    ) -> int:
        """Evaluate an integer feature flag.

        Args:
            flag_key: The flag key to evaluate.
            user: User context with attributes for targeting.
            default: Default value if flag not found or disabled.

        Returns:
            Integer flag value.

        Example:
            ```python
            rate_limit = client.int("api-rate-limit", user, default=100)
            page_size = client.int("page-size", user, default=20)
            ```
        """
        result = self._engine.evaluate(flag_key, user, default)

        value = result.value
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, float):
            return int(value)
        # Try to convert to int
        try:
            return int(value) if value is not None else default
        except (TypeError, ValueError):
            return default

    def float(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: float = 0.0,
    ) -> float:
        """Evaluate a float feature flag.

        Args:
            flag_key: The flag key to evaluate.
            user: User context with attributes for targeting.
            default: Default value if flag not found or disabled.

        Returns:
            Float flag value.

        Example:
            ```python
            threshold = client.float("threshold", user, default=0.5)
            ```
        """
        result = self._engine.evaluate(flag_key, user, default)

        value = result.value
        if isinstance(value, float):
            return value
        if isinstance(value, int) and not isinstance(value, bool):
            return float(value)
        # Try to convert to float
        try:
            return float(value) if value is not None else default
        except (TypeError, ValueError):
            return default

    def json(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: dict[str, Any] | list[Any] | None = None,
    ) -> dict[str, Any] | list[Any]:
        """Evaluate a JSON feature flag.

        Args:
            flag_key: The flag key to evaluate.
            user: User context with attributes for targeting.
            default: Default value if flag not found or disabled.

        Returns:
            JSON flag value (dict or list).

        Example:
            ```python
            config_val = client.json("feature-config", user, default={})
            items = client.json("default-items", user, default=[])
            ```
        """
        if default is None:
            default = {}

        result = self._engine.evaluate(flag_key, user, default)

        value = result.value
        if isinstance(value, dict):
            return value
        if isinstance(value, list):
            return value
        return default

    def variation(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: T,
    ) -> T:
        """Evaluate a feature flag with generic type.

        This is a generic method that returns the value with the
        same type as the default.

        Args:
            flag_key: The flag key to evaluate.
            user: User context with attributes for targeting.
            default: Default value if flag not found or disabled.

        Returns:
            Flag value with same type as default.

        Example:
            ```python
            # Returns bool
            enabled = client.variation("flag", user, False)

            # Returns str
            color = client.variation("flag", user, "blue")

            # Returns dict
            config_val = client.variation("flag", user, {"key": "value"})
            ```
        """
        result = self._engine.evaluate(flag_key, user, default)
        return result.value

    def evaluate_all(
        self,
        user: dict[str, Any],
        defaults: dict[str, Any] | None = None,
    ) -> dict[str, EvaluationResult]:
        """Evaluate all flags for a user.

        Args:
            user: User context with attributes for targeting.
            defaults: Optional dict of flag_key -> default value.

        Returns:
            Dictionary of flag_key -> EvaluationResult.

        Example:
            ```python
            results = client.evaluate_all(user)
            for key, result in results.items():
                print(f"{key}: {result.value} ({result.reason})")
            ```
        """
        return self._engine.evaluate_all(user, defaults)

    def all_flags(
        self,
        user: dict[str, Any],
        defaults: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Get all flag values for a user.

        This returns just the values, not the full evaluation results.

        Args:
            user: User context with attributes for targeting.
            defaults: Optional dict of flag_key -> default value.

        Returns:
            Dictionary of flag_key -> value.

        Example:
            ```python
            flags = client.all_flags(user)
            if flags.get("new-feature", False):
                show_new_feature()
            ```
        """
        results = self._engine.evaluate_all(user, defaults)
        return {key: result.value for key, result in results.items()}

    def is_enabled(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: bool = False,
    ) -> bool:
        """Check if a boolean flag is enabled.

        This is a convenience method for boolean flags.

        Args:
            flag_key: The flag key to check.
            user: User context with attributes for targeting.
            default: Default value if flag not found or disabled.

        Returns:
            True if flag is enabled, False otherwise.

        Example:
            ```python
            if client.is_enabled("new-feature", user):
                show_new_feature()
            ```
        """
        return self.bool_variation(flag_key, user, default)

    def get_flag_keys(self) -> list[str]:
        """Get all flag keys.

        Returns:
            List of all flag keys in the configuration.
        """
        return list(self._config.flags.keys())

    def get_segment_keys(self) -> list[str]:
        """Get all segment keys.

        Returns:
            List of all segment keys in the configuration.
        """
        return list(self._config.segments.keys())

    def is_user_in_segment(
        self,
        segment_key: str,
        user: dict[str, Any],
    ) -> bool:
        """Check if a user is in a segment.

        Args:
            segment_key: The segment key to check.
            user: User context with attributes.

        Returns:
            True if user is in segment, False otherwise.
        """
        return self._engine.is_user_in_segment(segment_key, user)


def create_client(
    config: FlagConfig,
    environment: str | None = None,
    logs_dir: str | Path | None = None,
) -> FeatureFlagClient:
    """Create a feature flag client.

    Factory function for creating a FeatureFlagClient.

    Args:
        config: Flag configuration to use.
        environment: Optional environment key for overrides.
        logs_dir: Optional directory for audit logs.

    Returns:
        FeatureFlagClient instance.

    Example:
        ```python
        from saassim.engine import create_client
        from saassim.models import FlagConfig

        config = FlagConfig(project="my-app")
        client = create_client(config, environment="production", logs_dir="logs")
        ```
    """
    return FeatureFlagClient(config, environment, logs_dir=logs_dir)
