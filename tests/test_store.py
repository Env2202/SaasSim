"""Tests for versioned store."""

import json
import tempfile
from pathlib import Path

import pytest

from saassim.models import (
    ConfigSnapshot,
    Environment,
    Flag,
    FlagConfig,
    Operator,
    Segment,
    SegmentRule,
    VersionInfo,
    VersionedStore,
)


class TestVersionedStore:
    """Tests for VersionedStore class."""

    def test_empty_store(self) -> None:
        """Test that a new store is empty."""
        store = VersionedStore()
        assert store.current_version == 0
        assert store.snapshots == []

    def test_save_config(self) -> None:
        """Test saving a configuration."""
        store = VersionedStore()
        config = FlagConfig(project="my-app")

        snapshot = store.save(config, "Initial configuration")

        assert snapshot.version == 1
        assert snapshot.message == "Initial configuration"
        assert snapshot.config.project == "my-app"
        assert snapshot.checksum is not None
        assert store.current_version == 1

    def test_save_multiple_versions(self) -> None:
        """Test saving multiple configurations."""
        store = VersionedStore()
        config1 = FlagConfig(project="my-app")

        snapshot1 = store.save(config1, "Version 1")
        assert snapshot1.version == 1
        assert snapshot1.parent_version is None

        config2 = FlagConfig(project="my-app")
        config2.flags["new-feature"] = Flag(key="new-feature", name="New Feature")

        snapshot2 = store.save(config2, "Add new-feature")
        assert snapshot2.version == 2
        assert snapshot2.parent_version == 1
        assert "new-feature" in snapshot2.changes["flags_added"]

    def test_load_latest(self) -> None:
        """Test loading the latest configuration."""
        store = VersionedStore()
        config1 = FlagConfig(project="my-app")
        store.save(config1, "Version 1")

        config2 = FlagConfig(project="my-app")
        config2.flags["feature-a"] = Flag(key="feature-a", name="Feature A")
        store.save(config2, "Add feature-a")

        loaded = store.load()
        assert "feature-a" in loaded.flags

    def test_load_specific_version(self) -> None:
        """Test loading a specific version."""
        store = VersionedStore()
        config1 = FlagConfig(project="my-app")
        config1.flags["feature-a"] = Flag(key="feature-a", name="Feature A")
        store.save(config1, "Version 1")

        config2 = FlagConfig(project="my-app")
        config2.flags["feature-b"] = Flag(key="feature-b", name="Feature B")
        store.save(config2, "Version 2")

        loaded_v1 = store.load(version=1)
        assert "feature-a" in loaded_v1.flags
        assert "feature-b" not in loaded_v1.flags

        loaded_v2 = store.load(version=2)
        assert "feature-b" in loaded_v2.flags

    def test_load_nonexistent_version(self) -> None:
        """Test loading a version that doesn't exist."""
        store = VersionedStore()
        config = FlagConfig(project="my-app")
        store.save(config, "Version 1")

        with pytest.raises(ValueError, match="does not exist"):
            store.load(version=99)

    def test_load_empty_store(self) -> None:
        """Test loading from an empty store."""
        store = VersionedStore()

        with pytest.raises(ValueError, match="No configurations"):
            store.load()

    def test_get_snapshot(self) -> None:
        """Test getting a snapshot."""
        store = VersionedStore()
        config = FlagConfig(project="my-app")
        store.save(config, "Test", author="alice")

        snapshot = store.get_snapshot()
        assert snapshot.author == "alice"
        assert snapshot.message == "Test"

    def test_list_versions(self) -> None:
        """Test listing all versions."""
        store = VersionedStore()
        config = FlagConfig(project="my-app")

        store.save(config, "Version 1", author="alice")
        store.save(config, "Version 2", author="bob")

        versions = store.list_versions()
        assert len(versions) == 2
        # Newest first
        assert versions[0].version == 2
        assert versions[0].author == "bob"
        assert versions[1].version == 1
        assert versions[1].author == "alice"

    def test_rollback(self) -> None:
        """Test rolling back to a previous version."""
        store = VersionedStore()

        config1 = FlagConfig(project="my-app")
        config1.flags["feature-a"] = Flag(key="feature-a", name="Feature A")
        store.save(config1, "Add feature-a")

        config2 = FlagConfig(project="my-app")
        config2.flags["feature-b"] = Flag(key="feature-b", name="Feature B")
        store.save(config2, "Add feature-b")

        assert store.current_version == 2

        # Rollback to version 1
        snapshot = store.rollback(1)
        assert snapshot.version == 3
        assert "Rollback to version 1" in snapshot.message

        # Verify the loaded config matches version 1
        loaded = store.load()
        assert "feature-a" in loaded.flags
        assert "feature-b" not in loaded.flags

    def test_diff(self) -> None:
        """Test comparing two versions."""
        store = VersionedStore()

        config1 = FlagConfig(project="my-app")
        config1.flags["feature-a"] = Flag(key="feature-a", name="Feature A")
        config1.segments["beta"] = Segment(
            key="beta", name="Beta", rules=[SegmentRule(attribute="beta", operator=Operator.IS_TRUE)]
        )
        store.save(config1, "Version 1")

        config2 = FlagConfig(project="my-app")
        config2.flags["feature-a"] = Flag(key="feature-a", name="Feature A")
        config2.flags["feature-b"] = Flag(key="feature-b", name="Feature B")
        config2.environments["prod"] = Environment(key="prod", name="Production")
        store.save(config2, "Version 2")

        diff = store.diff(1, 2)
        assert "feature-b" in diff["flags_added"]
        assert "prod" in diff["environments_added"]

    def test_export_json(self) -> None:
        """Test exporting configuration as JSON."""
        store = VersionedStore()
        config = FlagConfig(project="my-app")
        config.flags["test"] = Flag(key="test", name="Test")
        store.save(config, "Test")

        json_str = store.export_json()
        data = json.loads(json_str)
        assert data["project"] == "my-app"
        assert "test" in data["flags"]

    def test_export_yaml(self) -> None:
        """Test exporting configuration as YAML."""
        store = VersionedStore()
        config = FlagConfig(project="my-app")
        config.flags["test"] = Flag(key="test", name="Test")
        store.save(config, "Test")

        yaml_str = store.export_yaml()
        assert "project: my-app" in yaml_str
        assert "test:" in yaml_str

    def test_import_json(self) -> None:
        """Test importing configuration from JSON."""
        store = VersionedStore()

        json_str = """
        {
            "version": "1.0",
            "project": "imported-app",
            "flags": {
                "imported-flag": {
                    "key": "imported-flag",
                    "name": "Imported Flag"
                }
            }
        }
        """

        snapshot = store.import_json(json_str, "Imported from JSON")
        assert snapshot.config.project == "imported-app"
        assert "imported-flag" in snapshot.config.flags

    def test_import_yaml(self) -> None:
        """Test importing configuration from YAML."""
        store = VersionedStore()

        yaml_str = """
        version: "1.0"
        project: yaml-app
        flags:
          yaml-flag:
            key: yaml-flag
            name: YAML Flag
        """

        snapshot = store.import_yaml(yaml_str, "Imported from YAML")
        assert snapshot.config.project == "yaml-app"
        assert "yaml-flag" in snapshot.config.flags

    def test_save_to_file(self) -> None:
        """Test saving configuration to a file."""
        store = VersionedStore()
        config = FlagConfig(project="my-app")
        config.flags["test"] = Flag(key="test", name="Test")
        store.save(config, "Test")

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            pass

        try:
            store.save_to_file(f.name)
            content = Path(f.name).read_text()
            data = json.loads(content)
            assert data["project"] == "my-app"
        finally:
            Path(f.name).unlink()

    def test_load_from_file_json(self) -> None:
        """Test loading configuration from a JSON file."""
        store = VersionedStore()

        json_content = """
        {
            "version": "1.0",
            "project": "file-app",
            "flags": {
                "file-flag": {
                    "key": "file-flag",
                    "name": "File Flag"
                }
            }
        }
        """

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write(json_content)

        try:
            snapshot = store.load_from_file(f.name, "Loaded from file")
            assert snapshot.config.project == "file-app"
        finally:
            Path(f.name).unlink()

    def test_load_from_file_yaml(self) -> None:
        """Test loading configuration from a YAML file."""
        store = VersionedStore()

        yaml_content = """
        version: "1.0"
        project: yaml-file-app
        flags:
          yaml-flag:
            key: yaml-flag
            name: YAML File Flag
        """

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)

        try:
            snapshot = store.load_from_file(f.name, "Loaded from YAML file")
            assert snapshot.config.project == "yaml-file-app"
        finally:
            Path(f.name).unlink()

    def test_get_config_schema(self) -> None:
        """Test getting the JSON schema."""
        store = VersionedStore()
        schema = store.get_config_schema()

        assert "properties" in schema
        assert "project" in schema["properties"]
        assert "flags" in schema["properties"]

    def test_export_schema(self) -> None:
        """Test exporting the JSON schema."""
        store = VersionedStore()
        schema_str = store.export_schema()

        schema = json.loads(schema_str)
        assert "properties" in schema

    def test_changes_tracking(self) -> None:
        """Test that changes are tracked between versions."""
        store = VersionedStore()

        # Version 1: initial config
        config1 = FlagConfig(project="my-app")
        config1.flags["flag-a"] = Flag(key="flag-a", name="Flag A")
        config1.segments["seg-a"] = Segment(key="seg-a", name="Segment A")
        config1.environments["env-a"] = Environment(key="env-a", name="Env A")
        snapshot1 = store.save(config1, "Initial")

        # First version should show all as added
        assert "flag-a" in snapshot1.changes["flags_added"]
        assert "seg-a" in snapshot1.changes["segments_added"]
        assert "env-a" in snapshot1.changes["environments_added"]

        # Version 2: add and modify
        config2 = FlagConfig(project="my-app")
        config2.flags["flag-a"] = Flag(key="flag-a", name="Flag A Modified")
        config2.flags["flag-b"] = Flag(key="flag-b", name="Flag B")
        config2.segments["seg-a"] = Segment(key="seg-a", name="Segment A")
        config2.environments["env-a"] = Environment(key="env-a", name="Env A")
        snapshot2 = store.save(config2, "Add flag-b, modify flag-a")

        assert "flag-b" in snapshot2.changes["flags_added"]
        assert "flag-a" in snapshot2.changes["flags_modified"]

        # Version 3: remove
        config3 = FlagConfig(project="my-app")
        config3.flags["flag-a"] = Flag(key="flag-a", name="Flag A Modified")
        config3.environments["env-a"] = Environment(key="env-a", name="Env A")
        snapshot3 = store.save(config3, "Remove segment")

        assert "seg-a" in snapshot3.changes["segments_removed"]

    def test_config_isolation(self) -> None:
        """Test that modifying returned config doesn't affect stored config."""
        store = VersionedStore()
        config = FlagConfig(project="my-app")
        store.save(config, "Initial")

        loaded = store.load()
        loaded.flags["new-flag"] = Flag(key="new-flag", name="New")

        # Reload and verify it wasn't affected
        reloaded = store.load()
        assert "new-flag" not in reloaded.flags


class TestConfigSnapshot:
    """Tests for ConfigSnapshot model."""

    def test_snapshot_creation(self) -> None:
        """Test creating a snapshot."""
        config = FlagConfig(project="test")
        snapshot = ConfigSnapshot(
            version=1,
            config=config,
            timestamp="2024-01-15T10:00:00Z",
            checksum="abc123",
        )

        assert snapshot.version == 1
        assert snapshot.config.project == "test"
        assert snapshot.checksum == "abc123"
        assert snapshot.message is None
        assert snapshot.parent_version is None


class TestVersionInfo:
    """Tests for VersionInfo model."""

    def test_version_info_creation(self) -> None:
        """Test creating version info."""
        info = VersionInfo(
            version=1,
            timestamp="2024-01-15T10:00:00Z",
            message="Test message",
            author="alice",
            checksum="abc123",
        )

        assert info.version == 1
        assert info.message == "Test message"
        assert info.author == "alice"
