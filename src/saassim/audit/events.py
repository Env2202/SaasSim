"""Audit event models for logging.

This module defines the structure of audit events that are logged
for evaluations and configuration changes.

All events are append-only and written to JSONL files for durability.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class EventType(str, Enum):
    """Types of audit events.

    Attributes:
        EVALUATION: Flag evaluation event
        CONFIG_SAVE: Configuration saved
        CONFIG_LOAD: Configuration loaded
        CONFIG_ROLLBACK: Configuration rolled back
        CONFIG_IMPORT: Configuration imported from file
        CONFIG_EXPORT: Configuration exported to file
    """

    EVALUATION = "evaluation"
    CONFIG_SAVE = "config_save"
    CONFIG_LOAD = "config_load"
    CONFIG_ROLLBACK = "config_rollback"
    CONFIG_IMPORT = "config_import"
    CONFIG_EXPORT = "config_export"


class AuditEvent(BaseModel):
    """Base class for all audit events.

    All audit events are immutable and append-only. Each event has
    a unique ID and timestamp for tracking and replay.

    Attributes:
        event_id: Unique identifier for this event.
        event_type: Type of the event.
        timestamp: When the event occurred (ISO 8601).
        project: Project identifier.
        environment: Optional environment context.
        metadata: Additional metadata for the event.
    """

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: EventType
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    project: str
    environment: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvaluationEvent(AuditEvent):
    """Event logged for each flag evaluation.

    This event captures all information about a flag evaluation,
    including the user context, result, and reasoning.

    Attributes:
        flag_key: The flag that was evaluated.
        user_context: User context used for evaluation (sensitive fields masked).
        default_value: Default value passed by caller.
        result_value: The actual value returned.
        result_reason: Why this value was returned.
        matched_rule_name: Name of matched rule if applicable.
        matched_segment_key: Key of matched segment if applicable.
        rollout_percentage: Rollout percentage if applicable.
        bucket_value: Bucket value computed for rollout.
        evaluation_duration_ms: Time taken for evaluation.
        flag_version: Version of flag configuration used.
        config_version: Version of overall configuration.
    """

    event_type: EventType = EventType.EVALUATION
    flag_key: str
    user_context: dict[str, Any]
    default_value: Any
    result_value: Any
    result_reason: str
    matched_rule_name: str | None = None
    matched_segment_key: str | None = None
    rollout_percentage: int | None = None
    bucket_value: float | None = None
    evaluation_duration_ms: float | None = None
    flag_version: str | None = None
    config_version: str | None = None

    @classmethod
    def from_evaluation_result(
        cls,
        flag_key: str,
        user: dict[str, Any],
        default: Any,
        result: Any,
        reason: str,
        project: str,
        environment: str | None = None,
        matched_rule_name: str | None = None,
        matched_segment_key: str | None = None,
        rollout_percentage: int | None = None,
        bucket_value: float | None = None,
        duration_ms: float | None = None,
        flag_version: str | None = None,
        config_version: str | None = None,
        sensitive_fields: list[str] | None = None,
    ) -> "EvaluationEvent":
        """Create an evaluation event from an evaluation result.

        Args:
            flag_key: The flag that was evaluated.
            user: User context (will be masked for sensitive fields).
            default: Default value passed by caller.
            result: The actual value returned.
            reason: Why this value was returned.
            project: Project identifier.
            environment: Optional environment context.
            matched_rule_name: Name of matched rule if applicable.
            matched_segment_key: Key of matched segment if applicable.
            rollout_percentage: Rollout percentage if applicable.
            bucket_value: Bucket value computed for rollout.
            duration_ms: Time taken for evaluation.
            flag_version: Version of flag configuration used.
            config_version: Version of overall configuration.
            sensitive_fields: Fields to mask in user context.

        Returns:
            EvaluationEvent instance.
        """
        # Mask sensitive fields in user context
        masked_user = _mask_sensitive_fields(
            user, sensitive_fields or ["password", "token", "secret", "api_key"]
        )

        return cls(
            flag_key=flag_key,
            user_context=masked_user,
            default_value=default,
            result_value=result,
            result_reason=reason,
            project=project,
            environment=environment,
            matched_rule_name=matched_rule_name,
            matched_segment_key=matched_segment_key,
            rollout_percentage=rollout_percentage,
            bucket_value=bucket_value,
            evaluation_duration_ms=duration_ms,
            flag_version=flag_version,
            config_version=config_version,
        )


class ConfigChangeEvent(AuditEvent):
    """Event logged for configuration changes.

    This event captures changes to the configuration including
    saves, loads, rollbacks, imports, and exports.

    Attributes:
        change_type: Type of configuration change.
        version_from: Previous version (if applicable).
        version_to: New version (if applicable).
        changes: List of changes made.
        checksum: Configuration checksum.
        source: Source of the change (file path, user, etc.).
        snapshot_created: Whether a snapshot was created.
    """

    event_type: EventType = EventType.CONFIG_SAVE
    change_type: str  # "save", "load", "rollback", "import", "export"
    version_from: str | None = None
    version_to: str | None = None
    changes: list[str] = Field(default_factory=list)
    checksum: str | None = None
    source: str | None = None
    snapshot_created: bool = False

    @classmethod
    def create_save_event(
        cls,
        project: str,
        version: str,
        checksum: str,
        changes: list[str],
        environment: str | None = None,
    ) -> "ConfigChangeEvent":
        """Create a config save event."""
        return cls(
            event_type=EventType.CONFIG_SAVE,
            change_type="save",
            project=project,
            version_to=version,
            checksum=checksum,
            changes=changes,
            environment=environment,
            snapshot_created=True,
        )

    @classmethod
    def create_load_event(
        cls,
        project: str,
        version: str,
        checksum: str,
        source: str | None = None,
        environment: str | None = None,
    ) -> "ConfigChangeEvent":
        """Create a config load event."""
        return cls(
            event_type=EventType.CONFIG_LOAD,
            change_type="load",
            project=project,
            version_to=version,
            checksum=checksum,
            source=source,
            environment=environment,
        )

    @classmethod
    def create_rollback_event(
        cls,
        project: str,
        version_from: str,
        version_to: str,
        environment: str | None = None,
    ) -> "ConfigChangeEvent":
        """Create a config rollback event."""
        return cls(
            event_type=EventType.CONFIG_ROLLBACK,
            change_type="rollback",
            project=project,
            version_from=version_from,
            version_to=version_to,
            environment=environment,
        )

    @classmethod
    def create_import_event(
        cls,
        project: str,
        version: str,
        source: str,
        checksum: str,
        environment: str | None = None,
    ) -> "ConfigChangeEvent":
        """Create a config import event."""
        return cls(
            event_type=EventType.CONFIG_IMPORT,
            change_type="import",
            project=project,
            version_to=version,
            source=source,
            checksum=checksum,
            environment=environment,
        )

    @classmethod
    def create_export_event(
        cls,
        project: str,
        version: str,
        destination: str,
        environment: str | None = None,
    ) -> "ConfigChangeEvent":
        """Create a config export event."""
        return cls(
            event_type=EventType.CONFIG_EXPORT,
            change_type="export",
            project=project,
            version_to=version,
            source=destination,
            environment=environment,
        )


def _mask_sensitive_fields(
    data: dict[str, Any],
    sensitive_fields: list[str],
) -> dict[str, Any]:
    """Mask sensitive fields in a dictionary.

    Args:
        data: Dictionary to mask.
        sensitive_fields: List of field names to mask.

    Returns:
        Dictionary with sensitive fields masked.
    """
    result: dict[str, Any] = {}
    for key, value in data.items():
        if key.lower() in [f.lower() for f in sensitive_fields]:
            result[key] = "***MASKED***"
        elif isinstance(value, dict):
            result[key] = _mask_sensitive_fields(value, sensitive_fields)
        else:
            result[key] = value
    return result
