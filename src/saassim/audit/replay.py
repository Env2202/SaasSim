"""Audit replay functionality.

This module provides the ability to replay historical evaluations
to reproduce prior results. This is useful for debugging, testing,
and understanding how flag values changed over time.

The replay uses the audit log to reconstruct the configuration state
at any point in time and re-evaluate flags with that configuration.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from saassim.audit.events import ConfigChangeEvent, EvaluationEvent
from saassim.audit.logger import AuditLogger
from saassim.engine.engine import FlagEngine
from saassim.models import FlagConfig


@dataclass
class ReplayResult:
    """Result of replaying an evaluation.

    Attributes:
        original_event: The original evaluation event from the log.
        original_value: The value from the original evaluation.
        replayed_value: The value from the replayed evaluation.
        matches: Whether the replayed value matches the original.
        original_reason: Reason from original evaluation.
        replayed_reason: Reason from replayed evaluation.
        differences: List of differences if values don't match.
    """

    original_event: EvaluationEvent
    original_value: Any
    replayed_value: Any
    matches: bool
    original_reason: str
    replayed_reason: str
    differences: list[str] = field(default_factory=list)


class AuditReplay:
    """Replay historical evaluations from audit logs.

    This class allows replaying evaluations from the audit log to
    reproduce prior results. It can reconstruct the configuration
    state at any point in time.

    Attributes:
        logger: AuditLogger to read events from.
        config_store: Optional path to config snapshots.

    Example:
        ```python
        replay = AuditReplay(logger)

        # Replay all evaluations for a specific flag
        results = replay.replay_flag_evaluations("new-feature")

        # Check if all replays match
        for result in results:
            if not result.matches:
                print(f"Mismatch: {result.differences}")
        ```
    """

    def __init__(
        self,
        logger: AuditLogger,
        config_store: Path | None = None,
    ) -> None:
        """Initialize the audit replay.

        Args:
            logger: AuditLogger to read events from.
            config_store: Optional path to config snapshots directory.
        """
        self._logger = logger
        self._config_store = config_store

    def get_evaluations(
        self,
        flag_key: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int | None = None,
    ) -> list[EvaluationEvent]:
        """Get evaluation events from the audit log.

        Args:
            flag_key: Filter by flag key.
            start_time: Filter events after this time.
            end_time: Filter events before this time.
            limit: Maximum number of events to return.

        Returns:
            List of EvaluationEvents.
        """
        event_types = ["evaluation"]
        flag_keys = [flag_key] if flag_key else None

        events = self._logger.read_events(
            start_time=start_time,
            end_time=end_time,
            event_types=event_types,
            flag_keys=flag_keys,
            limit=limit,
        )

        return [e for e in events if isinstance(e, EvaluationEvent)]

    def replay_evaluation(
        self,
        event: EvaluationEvent,
        config: FlagConfig,
    ) -> ReplayResult:
        """Replay a single evaluation event.

        Args:
            event: The evaluation event to replay.
            config: The configuration to use for replay.

        Returns:
            ReplayResult with comparison information.
        """
        engine = FlagEngine(config, event.environment)

        # Reconstruct user context (note: sensitive fields are masked)
        user = event.user_context.copy()

        # Run evaluation

        # Compare results
        result = engine.evaluate(event.flag_key, user, event.default_value)
        matches = self._compare_values(event.result_value, result.value)
        differences = []

        if not matches:
            differences.append(
                f"Value mismatch: original={event.result_value!r}, replayed={result.value!r}"
            )

        if event.result_reason != result.reason.value:
            differences.append(
                f"Reason mismatch: original={event.result_reason}, replayed={result.reason.value}"
            )

        return ReplayResult(
            original_event=event,
            original_value=event.result_value,
            replayed_value=result.value,
            matches=matches and len(differences) == 0,
            original_reason=event.result_reason,
            replayed_reason=result.reason.value,
            differences=differences,
        )

    def replay_flag_evaluations(
        self,
        flag_key: str,
        config: FlagConfig,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int | None = None,
    ) -> list[ReplayResult]:
        """Replay all evaluations for a specific flag.

        Args:
            flag_key: The flag key to replay.
            config: The configuration to use for replay.
            start_time: Filter events after this time.
            end_time: Filter events before this time.
            limit: Maximum number of events to replay.

        Returns:
            List of ReplayResults.
        """
        events = self.get_evaluations(
            flag_key=flag_key,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
        )

        return [self.replay_evaluation(event, config) for event in events]

    def replay_all_evaluations(
        self,
        config: FlagConfig,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int | None = None,
    ) -> list[ReplayResult]:
        """Replay all evaluations.

        Args:
            config: The configuration to use for replay.
            start_time: Filter events after this time.
            end_time: Filter events before this time.
            limit: Maximum number of events to replay.

        Returns:
            List of ReplayResults.
        """
        events = self.get_evaluations(
            start_time=start_time,
            end_time=end_time,
            limit=limit,
        )

        return [self.replay_evaluation(event, config) for event in events]

    def get_evaluation_summary(
        self,
        flag_key: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> dict[str, Any]:
        """Get a summary of evaluations.

        Args:
            flag_key: Filter by flag key.
            start_time: Filter events after this time.
            end_time: Filter events before this time.

        Returns:
            Summary statistics dictionary.
        """
        events = self.get_evaluations(
            flag_key=flag_key,
            start_time=start_time,
            end_time=end_time,
        )

        if not events:
            return {
                "total_evaluations": 0,
                "flags": {},
            }

        # Aggregate by flag
        flags: dict[str, dict[str, Any]] = {}
        for event in events:
            if event.flag_key not in flags:
                flags[event.flag_key] = {
                    "count": 0,
                    "reasons": {},
                    "values": {},
                }

            flags[event.flag_key]["count"] += 1

            # Count by reason
            reason = event.result_reason
            flags[event.flag_key]["reasons"][reason] = (
                flags[event.flag_key]["reasons"].get(reason, 0) + 1
            )

            # Count by value (convert to string for counting)
            value_str = str(event.result_value)
            flags[event.flag_key]["values"][value_str] = (
                flags[event.flag_key]["values"].get(value_str, 0) + 1
            )

        return {
            "total_evaluations": len(events),
            "flags": flags,
            "start_time": events[0].timestamp if events else None,
            "end_time": events[-1].timestamp if events else None,
        }

    def get_config_changes(
        self,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> list[ConfigChangeEvent]:
        """Get configuration change events.

        Args:
            start_time: Filter events after this time.
            end_time: Filter events before this time.

        Returns:
            List of ConfigChangeEvents.
        """
        events = self._logger.read_events(
            start_time=start_time,
            end_time=end_time,
            event_types=[
                "config_save",
                "config_load",
                "config_rollback",
                "config_import",
                "config_export",
            ],
        )

        return [e for e in events if isinstance(e, ConfigChangeEvent)]

    def _compare_values(self, original: Any, replayed: Any) -> bool:
        """Compare two values for equality.

        Args:
            original: Original value.
            replayed: Replayed value.

        Returns:
            True if values are equal.
        """
        # Handle None
        if original is None and replayed is None:
            return True

        if original is None or replayed is None:
            return False

        # Handle dicts and lists
        if isinstance(original, dict) and isinstance(replayed, dict):
            return original == replayed

        if isinstance(original, list) and isinstance(replayed, list):
            return original == replayed

        # Handle other types
        return original == replayed

    def verify_replay_integrity(
        self,
        config: FlagConfig,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> dict[str, Any]:
        """Verify that all replays match their original values.

        This is useful for testing configuration changes to ensure
        they don't break historical evaluations.

        Args:
            config: The configuration to use for replay.
            start_time: Filter events after this time.
            end_time: Filter events before this time.

        Returns:
            Dictionary with verification results.
        """
        results = self.replay_all_evaluations(
            config=config,
            start_time=start_time,
            end_time=end_time,
        )

        mismatches = [r for r in results if not r.matches]

        return {
            "total_evaluations": len(results),
            "matches": len(results) - len(mismatches),
            "mismatches": len(mismatches),
            "mismatch_details": [
                {
                    "flag_key": r.original_event.flag_key,
                    "timestamp": r.original_event.timestamp,
                    "differences": r.differences,
                }
                for r in mismatches
            ],
        }
