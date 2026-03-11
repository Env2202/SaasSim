"""Flag evaluation engine.

This module provides the core logic for evaluating feature flags
against user contexts, including rule matching, segment evaluation,
and rollout calculations.

Example usage:

    from saassim.models import FlagConfig
    from saassim.engine import FlagEngine

    config = FlagConfig(project="my-app")
    engine = FlagEngine(config)

    user = {"user_id": "123", "country": "US", "beta": True}
    result = engine.evaluate("my-feature", user, default=False)
    print(f"Value: {result.value}, Reason: {result.reason}")
"""

import hashlib
import re
import time
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from saassim.engine.reasoning import (
    EvaluationReason,
    EvaluationResult,
    MatchDetail,
    RuleMatch,
    SegmentMatch,
)
from saassim.models import (
    Environment,
    Flag,
    FlagConfig,
    Operator,
    RuleCondition,
    Segment,
    SegmentRule,
)

if TYPE_CHECKING:
    from saassim.audit.logger import AuditLogger


class FlagEngine:
    """Engine for evaluating feature flags.

    The engine handles the complete evaluation pipeline:
    1. Check if flag exists
    2. Check if flag is enabled
    3. Evaluate targeting rules
    4. Check segment membership
    5. Apply rollout percentage
    6. Return default variation

    Attributes:
        config: The flag configuration to use.
        environment: Optional environment key for overrides.
        audit_logger: Optional audit logger for evaluation events.

    Example:
        ```python
        engine = FlagEngine(config)

        # Evaluate a flag
        result = engine.evaluate("my-feature", user, default=False)

        # Check reasoning
        if result.reason == EvaluationReason.RULE_MATCH:
            print(f"Matched rule: {result.matched_rule.rule_name}")
        ```
    """

    def __init__(
        self,
        config: FlagConfig,
        environment: str | None = None,
        audit_logger: "AuditLogger | None" = None,
    ) -> None:
        """Initialize the flag engine.

        Args:
            config: Flag configuration to use.
            environment: Optional environment key for overrides.
            audit_logger: Optional audit logger for evaluation events.
        """
        self._config = config
        self._environment = environment
        self._env_config: Environment | None = None
        self._audit_logger = audit_logger

        if environment and environment in config.environments:
            self._env_config = config.environments[environment]

    def evaluate(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: Any,
    ) -> EvaluationResult:
        """Evaluate a feature flag for a user.

        Args:
            flag_key: The flag key to evaluate.
            user: User context with attributes for targeting.
            default: Default value if flag not found or disabled.

        Returns:
            EvaluationResult with value and reasoning metadata.

        Example:
            ```python
            result = engine.evaluate("new-feature", user, default=False)
            if result.value:
                enable_new_feature()
            ```
        """
        start_time = time.perf_counter()
        timestamp = datetime.now(timezone.utc).isoformat()

        # Get the flag
        flag = self._get_flag(flag_key)
        if flag is None:
            result = EvaluationResult(
                flag_key=flag_key,
                value=default,
                reason=EvaluationReason.FLAG_NOT_FOUND,
                default_value=default,
                timestamp=timestamp,
            )
            self._log_evaluation(flag_key, user, default, result, start_time)
            return result

        # Check if flag is enabled
        if not flag.enabled:
            result = EvaluationResult(
                flag_key=flag_key,
                value=default,
                reason=EvaluationReason.DISABLED,
                default_value=default,
                timestamp=timestamp,
            )
            self._log_evaluation(flag_key, user, default, result, start_time)
            return result

        # Evaluate rules
        rule_result = self._evaluate_rules(flag, user, timestamp)
        if rule_result:
            self._log_evaluation(flag_key, user, default, rule_result, start_time)
            return rule_result

        # Apply rollout
        rollout_result = self._evaluate_rollout(flag, user, timestamp)
        if rollout_result:
            self._log_evaluation(flag_key, user, default, rollout_result, start_time)
            return rollout_result

        # Return default variation
        result = self._create_default_result(flag, timestamp)
        self._log_evaluation(flag_key, user, default, result, start_time)
        return result

    def _log_evaluation(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: Any,
        result: EvaluationResult,
        start_time: float,
    ) -> None:
        """Log an evaluation event if audit logging is enabled."""
        if self._audit_logger is None:
            return

        duration_ms = (time.perf_counter() - start_time) * 1000

        # Extract match details
        matched_rule_name = None
        matched_segment_key = None
        rollout_percentage = None
        bucket_value = None

        if result.match_detail:
            if result.match_detail.rule_match:
                matched_rule_name = result.match_detail.rule_match.rule_name
            if result.match_detail.segment_match:
                matched_segment_key = result.match_detail.segment_match.segment_key
            rollout_percentage = result.match_detail.rollout_percentage
            bucket_value = result.match_detail.bucket_value

        self._audit_logger.log_evaluation(
            flag_key=flag_key,
            user=user,
            default=default,
            result=result.value,
            reason=result.reason.value,
            environment=self._environment,
            matched_rule_name=matched_rule_name,
            matched_segment_key=matched_segment_key,
            rollout_percentage=rollout_percentage,
            bucket_value=bucket_value,
            duration_ms=duration_ms,
        )

    def _get_flag(self, flag_key: str) -> Flag | None:
        """Get a flag, applying environment overrides if present."""
        flag = self._config.flags.get(flag_key)
        if flag is None:
            return None

        # Apply environment overrides
        if self._env_config and flag_key in self._env_config.flag_overrides:
            overrides = self._env_config.flag_overrides[flag_key]
            # Create a modified flag with overrides
            flag_dict = flag.model_dump()
            flag_dict.update(overrides)
            return Flag.model_validate(flag_dict)

        return flag

    def _evaluate_rules(
        self,
        flag: Flag,
        user: dict[str, Any],
        timestamp: str,
    ) -> EvaluationResult | None:
        """Evaluate targeting rules for a flag."""
        for idx, rule in enumerate(flag.rules):
            if not rule.enabled:
                continue

            # Check if rule uses segment
            if rule.segment:
                segment_match = self._evaluate_segment(
                    rule.segment, user, idx, flag
                )
                if segment_match:
                    return EvaluationResult(
                        flag_key=flag.key,
                        value=rule.variation,
                        reason=EvaluationReason.SEGMENT_MATCH,
                        match_detail=MatchDetail(segment_match=segment_match),
                        default_value=None,
                        timestamp=timestamp,
                    )
                continue

            # Evaluate conditions
            if rule.conditions:
                match_result = self._evaluate_conditions(rule.conditions, user)
                if match_result["matched"]:
                    rule_match = RuleMatch(
                        rule_name=rule.name,
                        rule_index=idx,
                        variation=rule.variation,
                        conditions_matched=match_result["matched_conditions"],
                        conditions_evaluated=len(rule.conditions),
                    )
                    return EvaluationResult(
                        flag_key=flag.key,
                        value=rule.variation,
                        reason=EvaluationReason.RULE_MATCH,
                        match_detail=MatchDetail(rule_match=rule_match),
                        default_value=None,
                        timestamp=timestamp,
                    )

        return None

    def _evaluate_segment(
        self,
        segment_key: str,
        user: dict[str, Any],
        rule_index: int,
        flag: Flag,
    ) -> SegmentMatch | None:
        """Evaluate if user is in a segment."""
        segment = self._config.segments.get(segment_key)
        if segment is None:
            return None

        rules_matched: list[str] = []
        all_matched = True
        any_matched = False

        for rule in segment.rules:
            if self._evaluate_segment_rule(rule, user):
                rules_matched.append(f"{rule.attribute} {rule.operator.value}")
                any_matched = True
            else:
                all_matched = False

        # Determine if segment matches based on match_all setting
        matched = all_matched if segment.match_all else any_matched

        if matched:
            return SegmentMatch(
                segment_key=segment.key,
                segment_name=segment.name,
                rule_index=rule_index,
                rules_matched=rules_matched,
                match_all=segment.match_all,
            )

        return None

    def _evaluate_segment_rule(
        self,
        rule: SegmentRule,
        user: dict[str, Any],
    ) -> bool:
        """Evaluate a single segment rule."""
        result = self._evaluate_operator(
            user.get(rule.attribute),
            rule.operator,
            rule.value,
        )
        return not result if rule.negate else result

    def _evaluate_conditions(
        self,
        conditions: list[RuleCondition],
        user: dict[str, Any],
    ) -> dict[str, Any]:
        """Evaluate a list of conditions (AND logic)."""
        matched_conditions: list[str] = []
        all_matched = True

        for condition in conditions:
            attr_value = user.get(condition.attribute)
            if self._evaluate_operator(attr_value, condition.operator, condition.value):
                matched_conditions.append(
                    f"{condition.attribute} {condition.operator.value}"
                )
            else:
                all_matched = False
                break  # AND logic - stop on first failure

        return {
            "matched": all_matched,
            "matched_conditions": matched_conditions,
        }

    def _evaluate_operator(
        self,
        attr_value: Any,
        operator: Operator,
        expected: Any,
    ) -> bool:
        """Evaluate a single operator comparison."""
        if operator == Operator.IS_TRUE:
            return bool(attr_value) is True

        if operator == Operator.IS_FALSE:
            return bool(attr_value) is False

        if operator == Operator.IS_NULL:
            return attr_value is None

        if operator == Operator.IS_NOT_NULL:
            return attr_value is not None

        # For other operators, attr_value must not be None
        if attr_value is None:
            return False

        if operator == Operator.EQ:
            return bool(attr_value == expected)

        if operator == Operator.NE:
            return bool(attr_value != expected)

        if operator == Operator.GT:
            return self._compare_numbers(attr_value, expected, lambda a, b: a > b)

        if operator == Operator.GTE:
            return self._compare_numbers(attr_value, expected, lambda a, b: a >= b)

        if operator == Operator.LT:
            return self._compare_numbers(attr_value, expected, lambda a, b: a < b)

        if operator == Operator.LTE:
            return self._compare_numbers(attr_value, expected, lambda a, b: a <= b)

        if operator == Operator.CONTAINS:
            return bool(str(expected) in str(attr_value))

        if operator == Operator.STARTS_WITH:
            return bool(str(attr_value).startswith(str(expected)))

        if operator == Operator.ENDS_WITH:
            return bool(str(attr_value).endswith(str(expected)))

        if operator == Operator.MATCHES:
            try:
                return bool(re.search(str(expected), str(attr_value)))
            except re.error:
                return False

        if operator == Operator.IN:
            if isinstance(expected, list):
                return bool(attr_value in expected)
            return False

        if operator == Operator.NOT_IN:
            if isinstance(expected, list):
                return bool(attr_value not in expected)
            return True

        return False

    def _compare_numbers(
        self,
        attr_value: Any,
        expected: Any,
        comparator: Any,
    ) -> bool:
        """Compare two values as numbers."""
        try:
            return bool(comparator(float(attr_value), float(expected)))
        except (TypeError, ValueError):
            return False

    def _evaluate_rollout(
        self,
        flag: Flag,
        user: dict[str, Any],
        timestamp: str,
    ) -> EvaluationResult | None:
        """Evaluate rollout percentage."""
        if not flag.rollout:
            return None

        bucket_value = self._compute_bucket_value(
            flag.key,
            user.get(flag.rollout.bucket_by, user.get("user_id", "anonymous")),
            flag.rollout.seed,
        )

        included = bucket_value < flag.rollout.percentage

        if included:
            # User is included in rollout - return first variation
            if flag.variations:
                variation = flag.variations[0]
                return EvaluationResult(
                    flag_key=flag.key,
                    value=variation.value,
                    reason=EvaluationReason.ROLLOUT,
                    variation_index=0,
                    match_detail=MatchDetail(
                        rollout_percentage=flag.rollout.percentage,
                        rollout_included=True,
                        bucket_value=bucket_value,
                    ),
                    default_value=None,
                    timestamp=timestamp,
                )

        return None

    def _compute_bucket_value(
        self,
        flag_key: str,
        user_value: Any,
        seed: int | None,
    ) -> float:
        """Compute a bucket value (0-100) for rollout.

        Uses consistent hashing to ensure the same user always
        gets the same bucket value for a given flag.

        Args:
            flag_key: The flag key.
            user_value: The user value to bucket by.
            seed: Optional seed for bucketing.

        Returns:
            Float between 0 and 100.
        """
        hash_input = f"{seed or ''}{flag_key}{user_value}"
        hash_value = hashlib.md5(hash_input.encode()).hexdigest()
        # Take first 8 characters and convert to int
        bucket_int = int(hash_value[:8], 16)
        # Map to 0-100 range
        return (bucket_int % 10000) / 100.0

    def _create_default_result(
        self,
        flag: Flag,
        timestamp: str,
    ) -> EvaluationResult:
        """Create result for default variation."""
        # Find variation index
        variation_index = None
        for idx, var in enumerate(flag.variations):
            if var.value == flag.default_variation:
                variation_index = idx
                break

        return EvaluationResult(
            flag_key=flag.key,
            value=flag.default_variation,
            reason=EvaluationReason.DEFAULT,
            variation_index=variation_index,
            default_value=None,
            timestamp=timestamp,
        )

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
            results = engine.evaluate_all(user, {"new-feature": False})
            for key, result in results.items():
                print(f"{key}: {result.value} ({result.reason})")
            ```
        """
        defaults = defaults or {}
        results = {}

        for flag_key in self._config.flags:
            default = defaults.get(flag_key)
            results[flag_key] = self.evaluate(flag_key, user, default)

        return results

    def get_flag(self, flag_key: str) -> Flag | None:
        """Get a flag configuration.

        Args:
            flag_key: The flag key to get.

        Returns:
            The flag configuration or None if not found.
        """
        return self._get_flag(flag_key)

    def get_segment(self, segment_key: str) -> Segment | None:
        """Get a segment configuration.

        Args:
            segment_key: The segment key to get.

        Returns:
            The segment configuration or None if not found.
        """
        return self._config.segments.get(segment_key)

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

        Example:
            ```python
            if engine.is_user_in_segment("beta-users", user):
                show_beta_features()
            ```
        """
        segment = self._config.segments.get(segment_key)
        if segment is None:
            return False

        rules_matched = 0
        for rule in segment.rules:
            if self._evaluate_segment_rule(rule, user):
                rules_matched += 1

        if segment.match_all:
            return rules_matched == len(segment.rules)
        return rules_matched > 0
