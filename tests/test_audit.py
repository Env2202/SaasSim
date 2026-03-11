"""Tests for audit logging."""

import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from saassim.audit import (
    AuditEvent,
    AuditLogger,
    AuditReplay,
    ConfigChangeEvent,
    EvaluationEvent,
    EventType,
    ReplayResult,
)
from saassim.audit.events import _mask_sensitive_fields
from saassim.engine import FeatureFlagClient
from saassim.models import (
    Flag,
    FlagConfig,
    Operator,
    Rule,
    RuleCondition,
    Segment,
    SegmentRule,
    Variation,
)
from saassim.models.store import VersionedStore


@pytest.fixture
def temp_logs_dir() -> Path:
    """Create a temporary directory for logs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def audit_logger(temp_logs_dir: Path) -> AuditLogger:
    """Create an audit logger."""
    return AuditLogger(temp_logs_dir, project="test-project")


@pytest.fixture
def simple_config() -> FlagConfig:
    """Create a simple flag configuration."""
    return FlagConfig(
        project="test-project",
        flags={
            "test-flag": Flag(
                key="test-flag",
                name="Test Flag",
                enabled=True,
                default_variation=True,
            ),
            "rule-flag": Flag(
                key="rule-flag",
                name="Rule Flag",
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
    )


class TestAuditEvents:
    """Tests for audit event models."""

    def test_evaluation_event_creation(self) -> None:
        """Test creating an evaluation event."""
        event = EvaluationEvent(
            flag_key="test-flag",
            user_context={"user_id": "123"},
            default_value=False,
            result_value=True,
            result_reason="default",
            project="test-project",
        )

        assert event.flag_key == "test-flag"
        assert event.result_value is True
        assert event.result_reason == "default"
        assert event.event_type == EventType.EVALUATION
        assert event.event_id is not None
        assert event.timestamp is not None

    def test_evaluation_event_from_result(self) -> None:
        """Test creating evaluation event from result."""
        event = EvaluationEvent.from_evaluation_result(
            flag_key="test-flag",
            user={"user_id": "123", "password": "secret"},
            default=False,
            result=True,
            reason="rule_match",
            project="test-project",
            matched_rule_name="US users",
        )

        assert event.flag_key == "test-flag"
        assert event.result_value is True
        assert event.result_reason == "rule_match"
        assert event.matched_rule_name == "US users"
        # Password should be masked
        assert event.user_context["password"] == "***MASKED***"

    def test_config_change_event_creation(self) -> None:
        """Test creating a config change event."""
        event = ConfigChangeEvent.create_save_event(
            project="test-project",
            version="v1",
            checksum="abc123",
            changes=["Added flag 'test-flag'"],
        )

        assert event.change_type == "save"
        assert event.version_to == "v1"
        assert event.checksum == "abc123"
        assert event.event_type == EventType.CONFIG_SAVE

    def test_config_rollback_event(self) -> None:
        """Test creating a rollback event."""
        event = ConfigChangeEvent.create_rollback_event(
            project="test-project",
            version_from="v3",
            version_to="v1",
        )

        assert event.change_type == "rollback"
        assert event.version_from == "v3"
        assert event.version_to == "v1"
        assert event.event_type == EventType.CONFIG_ROLLBACK

    def test_mask_sensitive_fields(self) -> None:
        """Test masking sensitive fields."""
        data = {
            "user_id": "123",
            "password": "secret",
            "token": "abc123",
            "nested": {
                "api_key": "key123",
                "name": "test",
            },
        }

        masked = _mask_sensitive_fields(
            data, ["password", "token", "api_key"]
        )

        assert masked["user_id"] == "123"
        assert masked["password"] == "***MASKED***"
        assert masked["token"] == "***MASKED***"
        assert masked["nested"]["api_key"] == "***MASKED***"
        assert masked["nested"]["name"] == "test"

    def test_event_serialization(self) -> None:
        """Test event serialization to JSON."""
        event = EvaluationEvent(
            flag_key="test-flag",
            user_context={"user_id": "123"},
            default_value=False,
            result_value=True,
            result_reason="default",
            project="test-project",
        )

        json_str = event.model_dump_json()
        data = json.loads(json_str)

        assert data["flag_key"] == "test-flag"
        assert data["event_type"] == "evaluation"


class TestAuditLogger:
    """Tests for AuditLogger."""

    def test_logger_creation(self, temp_logs_dir: Path) -> None:
        """Test creating an audit logger."""
        logger = AuditLogger(temp_logs_dir, project="test-project")

        assert logger.logs_dir == temp_logs_dir
        assert logger.project == "test-project"

    def test_log_evaluation(self, audit_logger: AuditLogger) -> None:
        """Test logging an evaluation."""
        event = audit_logger.log_evaluation(
            flag_key="test-flag",
            user={"user_id": "123"},
            default=False,
            result=True,
            reason="default",
        )

        assert event.flag_key == "test-flag"
        assert event.result_value is True

        # Check file was created
        log_files = list(audit_logger.logs_dir.glob("test-project-*.jsonl"))
        assert len(log_files) == 1

    def test_log_config_change(self, audit_logger: AuditLogger) -> None:
        """Test logging a config change."""
        event = audit_logger.log_config_change(
            change_type="save",
            version="v1",
            checksum="abc123",
            changes=["Added flag"],
        )

        assert event.change_type == "save"
        assert event.version_to == "v1"

    def test_read_events(self, audit_logger: AuditLogger) -> None:
        """Test reading events from log."""
        # Log multiple events
        audit_logger.log_evaluation(
            flag_key="flag1",
            user={"user_id": "1"},
            default=False,
            result=True,
            reason="default",
        )
        audit_logger.log_evaluation(
            flag_key="flag2",
            user={"user_id": "2"},
            default=False,
            result=False,
            reason="disabled",
        )
        audit_logger.log_config_change(
            change_type="save",
            version="v1",
            checksum="abc",
        )

        # Read all events
        events = audit_logger.read_events()
        assert len(events) == 3

        # Read only evaluations
        eval_events = audit_logger.read_events(event_types=["evaluation"])
        assert len(eval_events) == 2

        # Read by flag key
        flag_events = audit_logger.read_events(flag_keys=["flag1"], event_types=["evaluation"])
        assert len(flag_events) == 1

    def test_event_count(self, audit_logger: AuditLogger) -> None:
        """Test getting event count."""
        assert audit_logger.get_event_count() == 0

        audit_logger.log_evaluation(
            flag_key="flag1",
            user={},
            default=False,
            result=True,
            reason="default",
        )
        assert audit_logger.get_event_count() == 1

        audit_logger.log_config_change(
            change_type="save",
            version="v1",
            checksum="abc",
        )
        assert audit_logger.get_event_count() == 2

    def test_get_log_files(self, audit_logger: AuditLogger) -> None:
        """Test getting log files."""
        assert len(audit_logger.get_log_files()) == 0

        audit_logger.log_evaluation(
            flag_key="flag1",
            user={},
            default=False,
            result=True,
            reason="default",
        )

        log_files = audit_logger.get_log_files()
        assert len(log_files) == 1
        assert log_files[0].name.startswith("test-project-")

    def test_clear_logs(self, audit_logger: AuditLogger) -> None:
        """Test clearing logs."""
        audit_logger.log_evaluation(
            flag_key="flag1",
            user={},
            default=False,
            result=True,
            reason="default",
        )
        assert audit_logger.get_event_count() == 1

        audit_logger.clear_logs()
        assert audit_logger.get_event_count() == 0


class TestAuditWithClient:
    """Tests for audit logging with FeatureFlagClient."""

    def test_client_with_audit_logging(
        self,
        temp_logs_dir: Path,
        simple_config: FlagConfig,
    ) -> None:
        """Test client with audit logging enabled."""
        client = FeatureFlagClient(
            simple_config,
            logs_dir=temp_logs_dir,
        )

        user = {"user_id": "123"}

        # Make evaluations
        client.bool_variation("test-flag", user, default=False)
        client.bool_variation("rule-flag", {"country": "US"}, default=False)

        # Check logs
        assert client.audit_logger is not None
        events = client.audit_logger.read_events()
        assert len(events) == 2

    def test_client_evaluations_logged(
        self,
        temp_logs_dir: Path,
        simple_config: FlagConfig,
    ) -> None:
        """Test that evaluations are logged correctly."""
        client = FeatureFlagClient(
            simple_config,
            logs_dir=temp_logs_dir,
        )

        user = {"user_id": "123", "country": "US"}
        result = client.evaluate("rule-flag", user, default=False)

        # Check log
        events = client.audit_logger.read_events()  # type: ignore[union-attr]
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, EvaluationEvent)
        assert event.flag_key == "rule-flag"
        assert event.result_value == result.value
        assert event.result_reason == result.reason.value

    def test_sensitive_field_masking(
        self,
        temp_logs_dir: Path,
        simple_config: FlagConfig,
    ) -> None:
        """Test that sensitive fields are masked in logs."""
        client = FeatureFlagClient(
            simple_config,
            logs_dir=temp_logs_dir,
        )

        user = {
            "user_id": "123",
            "password": "secret123",
            "api_key": "key123",
        }
        client.bool_variation("test-flag", user, default=False)

        events = client.audit_logger.read_events()  # type: ignore[union-attr]
        event = events[0]

        assert event.user_context["password"] == "***MASKED***"
        assert event.user_context["api_key"] == "***MASKED***"
        assert event.user_context["user_id"] == "123"


class TestAuditWithStore:
    """Tests for audit logging with VersionedStore."""

    def test_store_with_audit_logging(
        self,
        audit_logger: AuditLogger,
    ) -> None:
        """Test store with audit logging enabled."""
        store = VersionedStore(audit_logger=audit_logger)

        config = FlagConfig(project="test-project")
        store.save(config, "Initial config")

        events = audit_logger.read_events()
        assert len(events) == 1
        assert events[0].change_type == "save"

    def test_store_rollback_logged(
        self,
        audit_logger: AuditLogger,
    ) -> None:
        """Test that rollbacks are logged."""
        store = VersionedStore(audit_logger=audit_logger)

        config = FlagConfig(project="test-project")
        config.flags["flag1"] = Flag(key="flag1", name="Flag 1")
        store.save(config, "Add flag1")

        config.flags["flag2"] = Flag(key="flag2", name="Flag 2")
        store.save(config, "Add flag2")

        store.rollback(1)

        events = audit_logger.read_events()
        # 2 saves + 1 load + 1 rollback
        assert len(events) == 4

        rollback_event = [e for e in events if isinstance(e, ConfigChangeEvent) and e.change_type == "rollback"]
        assert len(rollback_event) == 1


class TestAuditReplay:
    """Tests for audit replay functionality."""

    def test_replay_get_evaluations(
        self,
        audit_logger: AuditLogger,
    ) -> None:
        """Test getting evaluations for replay."""
        # Log some evaluations
        audit_logger.log_evaluation(
            flag_key="flag1",
            user={"user_id": "1"},
            default=False,
            result=True,
            reason="default",
        )
        audit_logger.log_evaluation(
            flag_key="flag2",
            user={"user_id": "2"},
            default=False,
            result=False,
            reason="disabled",
        )

        replay = AuditReplay(audit_logger)
        events = replay.get_evaluations()

        assert len(events) == 2

    def test_replay_get_evaluations_by_flag(
        self,
        audit_logger: AuditLogger,
    ) -> None:
        """Test getting evaluations filtered by flag."""
        audit_logger.log_evaluation(
            flag_key="flag1",
            user={"user_id": "1"},
            default=False,
            result=True,
            reason="default",
        )
        audit_logger.log_evaluation(
            flag_key="flag2",
            user={"user_id": "2"},
            default=False,
            result=False,
            reason="disabled",
        )

        replay = AuditReplay(audit_logger)
        events = replay.get_evaluations(flag_key="flag1")

        assert len(events) == 1
        assert events[0].flag_key == "flag1"

    def test_replay_evaluation(
        self,
        audit_logger: AuditLogger,
        simple_config: FlagConfig,
    ) -> None:
        """Test replaying a single evaluation."""
        # Log an evaluation
        event = audit_logger.log_evaluation(
            flag_key="test-flag",
            user={"user_id": "123"},
            default=False,
            result=True,
            reason="default",
        )

        replay = AuditReplay(audit_logger)
        result = replay.replay_evaluation(event, simple_config)

        assert isinstance(result, ReplayResult)
        assert result.original_value is True
        assert result.replayed_value is True
        assert result.matches is True

    def test_replay_flag_evaluations(
        self,
        audit_logger: AuditLogger,
        simple_config: FlagConfig,
    ) -> None:
        """Test replaying all evaluations for a flag."""
        # Log multiple evaluations
        audit_logger.log_evaluation(
            flag_key="test-flag",
            user={"user_id": "1"},
            default=False,
            result=True,
            reason="default",
        )
        audit_logger.log_evaluation(
            flag_key="test-flag",
            user={"user_id": "2"},
            default=False,
            result=True,
            reason="default",
        )

        replay = AuditReplay(audit_logger)
        results = replay.replay_flag_evaluations("test-flag", simple_config)

        assert len(results) == 2
        assert all(r.matches for r in results)

    def test_replay_all_evaluations(
        self,
        audit_logger: AuditLogger,
        simple_config: FlagConfig,
    ) -> None:
        """Test replaying all evaluations."""
        audit_logger.log_evaluation(
            flag_key="test-flag",
            user={"user_id": "1"},
            default=False,
            result=True,
            reason="default",
        )
        audit_logger.log_evaluation(
            flag_key="rule-flag",
            user={"country": "US"},
            default=False,
            result=True,
            reason="rule_match",
        )

        replay = AuditReplay(audit_logger)
        results = replay.replay_all_evaluations(simple_config)

        assert len(results) == 2

    def test_get_evaluation_summary(
        self,
        audit_logger: AuditLogger,
    ) -> None:
        """Test getting evaluation summary."""
        audit_logger.log_evaluation(
            flag_key="flag1",
            user={"user_id": "1"},
            default=False,
            result=True,
            reason="default",
        )
        audit_logger.log_evaluation(
            flag_key="flag1",
            user={"user_id": "2"},
            default=False,
            result=False,
            reason="disabled",
        )
        audit_logger.log_evaluation(
            flag_key="flag2",
            user={"user_id": "3"},
            default=False,
            result=True,
            reason="rule_match",
        )

        replay = AuditReplay(audit_logger)
        summary = replay.get_evaluation_summary()

        assert summary["total_evaluations"] == 3
        assert "flag1" in summary["flags"]
        assert "flag2" in summary["flags"]
        assert summary["flags"]["flag1"]["count"] == 2

    def test_get_config_changes(
        self,
        audit_logger: AuditLogger,
    ) -> None:
        """Test getting config change events."""
        audit_logger.log_config_change(
            change_type="save",
            version="v1",
            checksum="abc",
        )
        audit_logger.log_config_change(
            change_type="rollback",
            version_from="v2",
            version_to="v1",
        )

        replay = AuditReplay(audit_logger)
        changes = replay.get_config_changes()

        assert len(changes) == 2

    def test_verify_replay_integrity(
        self,
        audit_logger: AuditLogger,
        simple_config: FlagConfig,
    ) -> None:
        """Test verifying replay integrity."""
        audit_logger.log_evaluation(
            flag_key="test-flag",
            user={"user_id": "1"},
            default=False,
            result=True,
            reason="default",
        )

        replay = AuditReplay(audit_logger)
        result = replay.verify_replay_integrity(simple_config)

        assert result["total_evaluations"] == 1
        assert result["matches"] == 1
        assert result["mismatches"] == 0


class TestAuditIntegration:
    """Integration tests for audit logging."""

    def test_full_workflow(
        self,
        temp_logs_dir: Path,
    ) -> None:
        """Test full workflow with client and store."""
        config = FlagConfig(
            project="test-project",
            flags={
                "feature-a": Flag(
                    key="feature-a",
                    name="Feature A",
                    enabled=True,
                    default_variation=False,
                ),
            },
        )

        # Create client with audit logging
        client = FeatureFlagClient(config, logs_dir=temp_logs_dir)

        # Make evaluations
        for i in range(5):
            user = {"user_id": f"user-{i}"}
            client.bool_variation("feature-a", user, default=False)

        # Verify logs
        assert client.audit_logger is not None
        events = client.audit_logger.read_events()
        assert len(events) == 5

        # Replay evaluations
        replay = AuditReplay(client.audit_logger)
        results = replay.replay_all_evaluations(config)
        assert len(results) == 5
        assert all(r.matches for r in results)

    def test_time_filtering(
        self,
        audit_logger: AuditLogger,
    ) -> None:
        """Test filtering events by time."""
        now = datetime.now(timezone.utc)

        # Log events
        audit_logger.log_evaluation(
            flag_key="flag1",
            user={},
            default=False,
            result=True,
            reason="default",
        )

        # Wait a bit
        import time
        time.sleep(0.01)

        audit_logger.log_evaluation(
            flag_key="flag2",
            user={},
            default=False,
            result=True,
            reason="default",
        )

        # Read with time filter
        replay = AuditReplay(audit_logger)

        # Get events after first event
        events = replay.get_evaluations(start_time=now - timedelta(seconds=1))
        assert len(events) == 2

        # Get events with limit
        events = replay.get_evaluations(limit=1)
        assert len(events) == 1
