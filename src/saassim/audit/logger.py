"""Append-only audit logger for writing events to JSONL files.

This module provides the AuditLogger class that writes audit events
to JSONL (JSON Lines) files in an append-only manner.

The logger creates daily log files and supports rotation based on
file size. All writes are atomic to ensure durability.
"""

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from saassim.audit.events import AuditEvent, ConfigChangeEvent, EvaluationEvent


class AuditLogger:
    """Append-only audit logger that writes to JSONL files.

    All events are written to JSONL files in a logs directory.
    Files are named by date and rotated when they exceed a size limit.

    Attributes:
        logs_dir: Directory where log files are stored.
        project: Project identifier for log file naming.
        max_file_size_mb: Maximum file size before rotation.
        sensitive_fields: Fields to mask in user contexts.

    Example:
        ```python
        logger = AuditLogger("logs", project="my-app")

        # Log an evaluation
        logger.log_evaluation(
            flag_key="new-feature",
            user={"user_id": "123"},
            default=False,
            result=True,
            reason="rule_match",
        )

        # Log a config change
        logger.log_config_change(
            change_type="save",
            version="v1.0.0",
            checksum="abc123",
            changes=["Added flag 'new-feature'"],
        )
        ```
    """

    def __init__(
        self,
        logs_dir: str | Path,
        project: str,
        max_file_size_mb: float = 10.0,
        sensitive_fields: list[str] | None = None,
    ) -> None:
        """Initialize the audit logger.

        Args:
            logs_dir: Directory where log files are stored.
            project: Project identifier for log file naming.
            max_file_size_mb: Maximum file size in MB before rotation.
            sensitive_fields: Fields to mask in user contexts.
        """
        self.logs_dir = Path(logs_dir)
        self.project = project
        self.max_file_size_mb = max_file_size_mb
        self.sensitive_fields = sensitive_fields or [
            "password",
            "token",
            "secret",
            "api_key",
            "authorization",
        ]
        self._lock = threading.Lock()
        self._current_file: Path | None = None
        self._ensure_logs_dir()

    def _ensure_logs_dir(self) -> None:
        """Ensure the logs directory exists."""
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def _get_log_file_path(self) -> Path:
        """Get the current log file path based on date.

        Returns:
            Path to the current log file.
        """
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return self.logs_dir / f"{self.project}-{date_str}.jsonl"

    def _should_rotate(self, file_path: Path) -> bool:
        """Check if the log file should be rotated.

        Args:
            file_path: Path to the log file.

        Returns:
            True if the file should be rotated.
        """
        if not file_path.exists():
            return False

        size_mb = file_path.stat().st_size / (1024 * 1024)
        return size_mb >= self.max_file_size_mb

    def _get_rotated_path(self, file_path: Path) -> Path:
        """Get a rotated file path.

        Args:
            file_path: Original file path.

        Returns:
            Rotated file path with timestamp suffix.
        """
        timestamp = datetime.now(timezone.utc).strftime("%H%M%S")
        stem = file_path.stem
        return file_path.parent / f"{stem}-{timestamp}.jsonl"

    def _write_event(self, event: AuditEvent) -> None:
        """Write an event to the log file.

        This method is thread-safe and uses atomic writes.

        Args:
            event: The event to write.
        """
        with self._lock:
            log_file = self._get_log_file_path()

            # Rotate if needed
            if self._should_rotate(log_file):
                rotated = self._get_rotated_path(log_file)
                log_file.rename(rotated)
                log_file = self._get_log_file_path()

            # Append event as JSON line
            event_json = event.model_dump_json()
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(event_json + "\n")
                f.flush()
                os.fsync(f.fileno())

    def log_evaluation(
        self,
        flag_key: str,
        user: dict[str, Any],
        default: Any,
        result: Any,
        reason: str,
        environment: str | None = None,
        matched_rule_name: str | None = None,
        matched_segment_key: str | None = None,
        rollout_percentage: int | None = None,
        bucket_value: float | None = None,
        duration_ms: float | None = None,
        flag_version: str | None = None,
        config_version: str | None = None,
    ) -> EvaluationEvent:
        """Log a flag evaluation event.

        Args:
            flag_key: The flag that was evaluated.
            user: User context used for evaluation.
            default: Default value passed by caller.
            result: The actual value returned.
            reason: Why this value was returned.
            environment: Optional environment context.
            matched_rule_name: Name of matched rule if applicable.
            matched_segment_key: Key of matched segment if applicable.
            rollout_percentage: Rollout percentage if applicable.
            bucket_value: Bucket value computed for rollout.
            duration_ms: Time taken for evaluation.
            flag_version: Version of flag configuration used.
            config_version: Version of overall configuration.

        Returns:
            The created EvaluationEvent.
        """
        event = EvaluationEvent.from_evaluation_result(
            flag_key=flag_key,
            user=user,
            default=default,
            result=result,
            reason=reason,
            project=self.project,
            environment=environment,
            matched_rule_name=matched_rule_name,
            matched_segment_key=matched_segment_key,
            rollout_percentage=rollout_percentage,
            bucket_value=bucket_value,
            duration_ms=duration_ms,
            flag_version=flag_version,
            config_version=config_version,
            sensitive_fields=self.sensitive_fields,
        )
        self._write_event(event)
        return event

    def log_config_change(
        self,
        change_type: str,
        version: str | None = None,
        version_from: str | None = None,
        version_to: str | None = None,
        checksum: str | None = None,
        changes: list[str] | None = None,
        source: str | None = None,
        environment: str | None = None,
    ) -> ConfigChangeEvent:
        """Log a configuration change event.

        Args:
            change_type: Type of change (save, load, rollback, import, export).
            version: Version for simple events.
            version_from: Previous version for rollback.
            version_to: New version.
            checksum: Configuration checksum.
            changes: List of changes made.
            source: Source of the change.
            environment: Optional environment context.

        Returns:
            The created ConfigChangeEvent.
        """
        if version and not version_to:
            version_to = version

        event = ConfigChangeEvent(
            project=self.project,
            environment=environment,
            change_type=change_type,
            version_from=version_from,
            version_to=version_to,
            checksum=checksum,
            changes=changes or [],
            source=source,
        )
        self._write_event(event)
        return event

    def log_event(self, event: AuditEvent) -> None:
        """Log a pre-constructed audit event.

        Args:
            event: The event to log.
        """
        self._write_event(event)

    def read_events(
        self,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        event_types: list[str] | None = None,
        flag_keys: list[str] | None = None,
        limit: int | None = None,
    ) -> list[AuditEvent]:
        """Read events from log files with optional filtering.

        Args:
            start_time: Filter events after this time.
            end_time: Filter events before this time.
            event_types: Filter by event types.
            flag_keys: Filter by flag keys (for evaluation events).
            limit: Maximum number of events to return.

        Returns:
            List of matching events.
        """
        events: list[AuditEvent] = []

        for log_file in sorted(self.logs_dir.glob(f"{self.project}-*.jsonl")):
            with open(log_file, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue

                    event_data = json.loads(line)
                    event = self._parse_event(event_data)

                    if event is None:
                        continue

                    # Apply filters
                    if start_time:
                        event_time = datetime.fromisoformat(event.timestamp)
                        if event_time < start_time:
                            continue

                    if end_time:
                        event_time = datetime.fromisoformat(event.timestamp)
                        if event_time > end_time:
                            continue

                    if event_types and event.event_type.value not in event_types:
                        continue

                    if flag_keys and hasattr(event, "flag_key"):
                        if event.flag_key not in flag_keys:
                            continue

                    events.append(event)

                    if limit and len(events) >= limit:
                        return events

        return events

    def _parse_event(self, data: dict[str, Any]) -> AuditEvent | None:
        """Parse an event from JSON data.

        Args:
            data: Event data dictionary.

        Returns:
            Parsed AuditEvent or None if unknown type.
        """
        event_type = data.get("event_type")

        if event_type == "evaluation":
            return EvaluationEvent.model_validate(data)
        elif event_type in ("config_save", "config_load",
            "config_rollback", "config_import", "config_export"):
            return ConfigChangeEvent.model_validate(data)
        else:
            return None

    def get_event_count(self) -> int:
        """Get the total number of events in all log files.

        Returns:
            Total event count.
        """
        count = 0
        for log_file in self.logs_dir.glob(f"{self.project}-*.jsonl"):
            with open(log_file, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        count += 1
        return count

    def get_log_files(self) -> list[Path]:
        """Get all log file paths.

        Returns:
            List of log file paths sorted by name.
        """
        return sorted(self.logs_dir.glob(f"{self.project}-*.jsonl"))

    def clear_logs(self) -> None:
        """Clear all log files.

        Use with caution - this deletes all audit history.
        """
        for log_file in self.logs_dir.glob(f"{self.project}-*.jsonl"):
            log_file.unlink()
