"""Versioned store for managing configuration snapshots.

This module provides a versioned store that maintains a history of
configuration changes, allowing rollback and version tracking.

Example usage:

    store = VersionedStore()

    # Create initial configuration
    config = FlagConfig(project="my-app")
    config.flags["new-feature"] = Flag(key="new-feature", name="New Feature")

    # Save configuration
    snapshot = store.save(config, "Initial configuration")
    print(f"Created version {snapshot.version}")

    # Load latest configuration
    current = store.load()

    # Load specific version
    old_config = store.load(version=1)

    # List all versions
    versions = store.list_versions()
    for v in versions:
        print(f"Version {v.version}: {v.message}")
"""

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field

from saassim.models.base import FlagConfig

if TYPE_CHECKING:
    from saassim.audit.logger import AuditLogger


class ConfigSnapshot(BaseModel):
    """A snapshot of configuration at a point in time.

    Attributes:
        version: Monotonically increasing version number.
        config: The configuration at this version.
        timestamp: When this snapshot was created (ISO 8601).
        message: Optional commit message describing the change.
        checksum: SHA-256 checksum of the configuration for integrity.
        parent_version: Version number of the parent snapshot (None for initial).
        changes: Summary of changes from parent version.
        author: Optional author of this change.
        metadata: Additional metadata about this snapshot.
    """

    version: int = Field(description="Version number (monotonically increasing)")
    config: FlagConfig = Field(description="The configuration snapshot")
    timestamp: str = Field(description="Creation timestamp (ISO 8601)")
    message: str | None = Field(default=None, description="Commit message")
    checksum: str = Field(description="SHA-256 checksum of configuration")
    parent_version: int | None = Field(default=None, description="Parent version number")
    changes: dict[str, Any] = Field(
        default_factory=dict, description="Summary of changes from parent"
    )
    author: str | None = Field(default=None, description="Author of this change")
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Additional metadata"
    )


class VersionInfo(BaseModel):
    """Brief information about a configuration version.

    Used for listing versions without loading full configurations.

    Attributes:
        version: Version number.
        timestamp: When this version was created.
        message: Commit message.
        author: Author of the change.
        checksum: Configuration checksum.
    """

    version: int = Field(description="Version number")
    timestamp: str = Field(description="Creation timestamp")
    message: str | None = Field(default=None, description="Commit message")
    author: str | None = Field(default=None, description="Author")
    checksum: str = Field(description="Configuration checksum")


class VersionedStore:
    """A versioned store for configuration management.

    The store maintains a history of configuration snapshots, allowing:
    - Saving new versions with commit messages
    - Loading specific versions or the latest
    - Rolling back to previous versions
    - Tracking changes between versions
    - Audit logging of all changes

    Attributes:
        snapshots: List of configuration snapshots in version order.
        audit_logger: Optional audit logger for change events.

    Example:
        ```python
        store = VersionedStore()

        # Save initial config
        config = FlagConfig(project="my-app")
        snapshot = store.save(config, "Initial setup")

        # Make changes and save
        config.flags["feature-a"] = Flag(key="feature-a", name="Feature A")
        store.save(config, "Add feature A")

        # Rollback if needed
        store.rollback(1)
        ```
    """

    def __init__(self, audit_logger: "AuditLogger | None" = None) -> None:
        """Initialize an empty versioned store.

        Args:
            audit_logger: Optional audit logger for change events.
        """
        self._snapshots: list[ConfigSnapshot] = []
        self._current_version: int = 0
        self._audit_logger = audit_logger

    @property
    def snapshots(self) -> list[ConfigSnapshot]:
        """Return list of all snapshots."""
        return list(self._snapshots)

    @property
    def current_version(self) -> int:
        """Return the current (latest) version number."""
        return self._current_version

    def _compute_checksum(self, config: FlagConfig) -> str:
        """Compute SHA-256 checksum of configuration."""
        config_json = config.model_dump_json(exclude_none=True, indent=None)
        return hashlib.sha256(config_json.encode()).hexdigest()[:16]

    def _compute_changes(
        self, old_config: FlagConfig | None, new_config: FlagConfig
    ) -> dict[str, Any]:
        """Compute summary of changes between configurations."""
        changes: dict[str, Any] = {
            "flags_added": [],
            "flags_removed": [],
            "flags_modified": [],
            "segments_added": [],
            "segments_removed": [],
            "segments_modified": [],
            "environments_added": [],
            "environments_removed": [],
            "environments_modified": [],
        }

        if old_config is None:
            changes["flags_added"] = list(new_config.flags.keys())
            changes["segments_added"] = list(new_config.segments.keys())
            changes["environments_added"] = list(new_config.environments.keys())
            return changes

        # Compare flags
        old_flags = set(old_config.flags.keys())
        new_flags = set(new_config.flags.keys())
        changes["flags_added"] = list(new_flags - old_flags)
        changes["flags_removed"] = list(old_flags - new_flags)

        for key in old_flags & new_flags:
            if old_config.flags[key] != new_config.flags[key]:
                changes["flags_modified"].append(key)

        # Compare segments
        old_segments = set(old_config.segments.keys())
        new_segments = set(new_config.segments.keys())
        changes["segments_added"] = list(new_segments - old_segments)
        changes["segments_removed"] = list(old_segments - new_segments)

        for key in old_segments & new_segments:
            if old_config.segments[key] != new_config.segments[key]:
                changes["segments_modified"].append(key)

        # Compare environments
        old_envs = set(old_config.environments.keys())
        new_envs = set(new_config.environments.keys())
        changes["environments_added"] = list(new_envs - old_envs)
        changes["environments_removed"] = list(old_envs - new_envs)

        for key in old_envs & new_envs:
            if old_config.environments[key] != new_config.environments[key]:
                changes["environments_modified"].append(key)

        return changes

    def _format_changes_list(self, changes: dict[str, Any]) -> list[str]:
        """Format changes dict into a list of human-readable strings."""
        result = []

        if changes.get("flags_added"):
            result.append(f"Flags added: {', '.join(changes['flags_added'])}")
        if changes.get("flags_removed"):
            result.append(f"Flags removed: {', '.join(changes['flags_removed'])}")
        if changes.get("flags_modified"):
            result.append(f"Flags modified: {', '.join(changes['flags_modified'])}")
        if changes.get("segments_added"):
            result.append(f"Segments added: {', '.join(changes['segments_added'])}")
        if changes.get("segments_removed"):
            result.append(f"Segments removed: {', '.join(changes['segments_removed'])}")
        if changes.get("segments_modified"):
            result.append(f"Segments modified: {', '.join(changes['segments_modified'])}")
        if changes.get("environments_added"):
            result.append(f"Environments added: {', '.join(changes['environments_added'])}")
        if changes.get("environments_removed"):
            result.append(f"Environments removed: {', '.join(changes['environments_removed'])}")
        if changes.get("environments_modified"):
            result.append(f"Environments modified: {', '.join(changes['environments_modified'])}")

        return result

    def _log_config_change(
        self,
        change_type: str,
        version: str,
        checksum: str,
        changes: dict[str, Any],
        version_from: str | None = None,
        source: str | None = None,
    ) -> None:
        """Log a configuration change event."""
        if self._audit_logger is None:
            return

        self._audit_logger.log_config_change(
            change_type=change_type,
            version=version,
            version_from=version_from,
            checksum=checksum,
            changes=self._format_changes_list(changes),
            source=source,
        )

    def save(
        self,
        config: FlagConfig,
        message: str | None = None,
        author: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ConfigSnapshot:
        """Save a new configuration version.

        Args:
            config: The configuration to save.
            message: Optional commit message describing the change.
            author: Optional author of this change.
            metadata: Optional additional metadata.

        Returns:
            The created snapshot.

        Example:
            ```python
            config = FlagConfig(project="my-app")
            snapshot = store.save(config, "Initial configuration", author="alice")
            print(f"Saved version {snapshot.version}")
            ```
        """
        # Deep copy the config to prevent external modifications
        config_copy = copy.deepcopy(config)

        # Compute checksum and changes
        checksum = self._compute_checksum(config_copy)
        old_config = self._snapshots[-1].config if self._snapshots else None
        changes = self._compute_changes(old_config, config_copy)

        # Create snapshot
        self._current_version += 1
        snapshot = ConfigSnapshot(
            version=self._current_version,
            config=config_copy,
            timestamp=datetime.now(timezone.utc).isoformat(),
            message=message,
            checksum=checksum,
            parent_version=self._current_version - 1 if self._current_version > 1 else None,
            changes=changes,
            author=author,
            metadata=metadata or {},
        )

        self._snapshots.append(snapshot)

        # Log the change
        self._log_config_change(
            change_type="save",
            version=str(self._current_version),
            checksum=checksum,
            changes=changes,
        )

        return snapshot

    def load(self, version: int | None = None) -> FlagConfig:
        """Load a configuration version.

        Args:
            version: Version to load, or None for latest.

        Returns:
            The configuration at the specified version.

        Raises:
            ValueError: If the version doesn't exist.

        Example:
            ```python
            # Load latest
            current = store.load()

            # Load specific version
            old = store.load(version=1)
            ```
        """
        if not self._snapshots:
            raise ValueError("No configurations have been saved")

        if version is None:
            snapshot = self._snapshots[-1]
        elif version < 1 or version > self._current_version:
            raise ValueError(
                f"Version {version} does not exist. "
                f"Available versions: 1-{self._current_version}"
            )
        else:
            snapshot = self._snapshots[version - 1]

        # Log the load
        if self._audit_logger:
            self._audit_logger.log_config_change(
                change_type="load",
                version=str(snapshot.version),
                checksum=snapshot.checksum,
            )

        return copy.deepcopy(snapshot.config)

    def get_snapshot(self, version: int | None = None) -> ConfigSnapshot:
        """Get a snapshot by version.

        Args:
            version: Version to get, or None for latest.

        Returns:
            The snapshot at the specified version.

        Raises:
            ValueError: If the version doesn't exist.
        """
        if not self._snapshots:
            raise ValueError("No snapshots exist")

        if version is None:
            return self._snapshots[-1]

        if version < 1 or version > self._current_version:
            raise ValueError(
                f"Version {version} does not exist. "
                f"Available versions: 1-{self._current_version}"
            )

        return self._snapshots[version - 1]

    def list_versions(self) -> list[VersionInfo]:
        """List all versions with brief information.

        Returns:
            List of version information, newest first.

        Example:
            ```python
            for info in store.list_versions():
                print(f"v{info.version}: {info.message}")
            ```
        """
        return [
            VersionInfo(
                version=s.version,
                timestamp=s.timestamp,
                message=s.message,
                author=s.author,
                checksum=s.checksum,
            )
            for s in reversed(self._snapshots)
        ]

    def rollback(self, version: int) -> ConfigSnapshot:
        """Rollback to a previous version.

        This creates a new version with the configuration from the
        specified version.

        Args:
            version: Version to rollback to.

        Returns:
            The new snapshot created by the rollback.

        Raises:
            ValueError: If the version doesn't exist.

        Example:
            ```python
            # Rollback to version 1
            snapshot = store.rollback(1)
            print(f"Rolled back to v1, now at v{snapshot.version}")
            ```
        """
        old_config = self.load(version)
        old_version = self._current_version

        # Temporarily disable audit logging to avoid double-logging
        logger = self._audit_logger
        self._audit_logger = None

        snapshot = self.save(
            old_config,
            message=f"Rollback to version {version}",
            metadata={"rollback_from": old_version},
        )

        # Re-enable audit logging and log the rollback
        self._audit_logger = logger
        if self._audit_logger:
            self._audit_logger.log_config_change(
                change_type="rollback",
                version=str(snapshot.version),
                version_from=str(old_version),
                checksum=snapshot.checksum,
                changes=[f"Rollback to version {version}"],
            )

        return snapshot

    def diff(self, version1: int, version2: int) -> dict[str, Any]:
        """Compare two versions.

        Args:
            version1: First version to compare.
            version2: Second version to compare.

        Returns:
            Dictionary describing the differences.

        Example:
            ```python
            changes = store.diff(1, 2)
            print(f"Flags added: {changes['flags_added']}")
            ```
        """
        config1 = self.load(version1)
        config2 = self.load(version2)
        return self._compute_changes(config1, config2)

    def export_json(self, version: int | None = None) -> str:
        """Export a configuration as JSON.

        Args:
            version: Version to export, or None for latest.

        Returns:
            JSON string of the configuration.
        """
        config = self.load(version)
        return config.model_dump_json(exclude_none=True, indent=2)

    def export_yaml(self, version: int | None = None) -> str:
        """Export a configuration as YAML.

        Args:
            version: Version to export, or None for latest.

        Returns:
            YAML string of the configuration.
        """
        import yaml

        config = self.load(version)
        return yaml.dump(
            config.model_dump(exclude_none=True),
            default_flow_style=False,
            sort_keys=False,
        )

    def import_json(
        self,
        json_str: str,
        message: str | None = None,
        author: str | None = None,
        source: str | None = None,
    ) -> ConfigSnapshot:
        """Import a configuration from JSON.

        Args:
            json_str: JSON string to import.
            message: Optional commit message.
            author: Optional author.
            source: Optional source identifier.

        Returns:
            The created snapshot.
        """
        config = FlagConfig.model_validate_json(json_str)

        # Temporarily disable audit logging to avoid double-logging
        logger = self._audit_logger
        self._audit_logger = None

        snapshot = self.save(config, message=message, author=author)

        # Re-enable and log import
        self._audit_logger = logger
        if self._audit_logger:
            self._audit_logger.log_config_change(
                change_type="import",
                version=str(snapshot.version),
                checksum=snapshot.checksum,
                source=source or "json_string",
                changes=self._format_changes_list(snapshot.changes),
            )

        return snapshot

    def import_yaml(
        self,
        yaml_str: str,
        message: str | None = None,
        author: str | None = None,
        source: str | None = None,
    ) -> ConfigSnapshot:
        """Import a configuration from YAML.

        Args:
            yaml_str: YAML string to import.
            message: Optional commit message.
            author: Optional author.
            source: Optional source identifier.

        Returns:
            The created snapshot.
        """
        import yaml

        data = yaml.safe_load(yaml_str)
        config = FlagConfig.model_validate(data)

        # Temporarily disable audit logging to avoid double-logging
        logger = self._audit_logger
        self._audit_logger = None

        snapshot = self.save(config, message=message, author=author)

        # Re-enable and log import
        self._audit_logger = logger
        if self._audit_logger:
            self._audit_logger.log_config_change(
                change_type="import",
                version=str(snapshot.version),
                checksum=snapshot.checksum,
                source=source or "yaml_string",
                changes=self._format_changes_list(snapshot.changes),
            )

        return snapshot

    def save_to_file(self, path: Path | str, version: int | None = None) -> None:
        """Save a configuration to a file.

        Args:
            path: File path to save to.
            version: Version to save, or None for latest.
        """
        path = Path(path)
        config = self.load(version)
        content = config.model_dump_json(exclude_none=True, indent=2)
        path.write_text(content)

        # Log export
        if self._audit_logger:
            self._audit_logger.log_config_change(
                change_type="export",
                version=str(version or self._current_version),
                source=str(path),
                changes=[],
            )

    def load_from_file(
        self,
        path: Path | str,
        message: str | None = None,
        author: str | None = None,
    ) -> ConfigSnapshot:
        """Load a configuration from a file.

        Args:
            path: File path to load from.
            message: Optional commit message.
            author: Optional author.

        Returns:
            The created snapshot.
        """
        path = Path(path)
        content = path.read_text()

        if path.suffix in (".yaml", ".yml"):
            return self.import_yaml(content, message=message, author=author, source=str(path))
        else:
            return self.import_json(content, message=message, author=author, source=str(path))

    def get_config_schema(self) -> dict[str, Any]:
        """Get the JSON schema for FlagConfig.

        Returns:
            JSON schema dictionary.
        """
        return FlagConfig.model_json_schema()

    def export_schema(self) -> str:
        """Export the JSON schema as a JSON string.

        Returns:
            JSON string of the schema.
        """
        schema = self.get_config_schema()
        return json.dumps(schema, indent=2)
