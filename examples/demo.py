#!/usr/bin/env python3
"""
Demo script showing how to use SaasSim with example configurations.

This script demonstrates:
1. Loading configuration from files
2. Evaluating flags for users
3. Using the audit logging feature
4. Replaying evaluations

Usage:
    python examples/demo.py
"""

import json
import sys
from pathlib import Path

# Add src to path for development
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from saassim.engine import FeatureFlagClient, EvaluationReason
from saassim.audit import AuditLogger, AuditReplay
from saassim.models import FlagConfig


def load_users() -> list[dict]:
    """Load sample users from data file."""
    users_file = Path(__file__).parent / "data" / "users.json"
    with open(users_file) as f:
        data = json.load(f)
    return data["users"]


def load_config(name: str) -> FlagConfig:
    """Load configuration from example file."""
    examples_dir = Path(__file__).parent
    config_file = examples_dir / name

    if config_file.suffix in (".yaml", ".yml"):
        import yaml
        with open(config_file) as f:
            data = yaml.safe_load(f)
        return FlagConfig.model_validate(data)
    else:
        with open(config_file) as f:
            return FlagConfig.model_validate_json(f.read())


def demo_basic_evaluation():
    """Demo basic flag evaluation."""
    print("\n" + "=" * 60)
    print("DEMO: Basic Flag Evaluation")
    print("=" * 60)

    # Load configuration
    config = load_config("ecommerce.json")
    client = FeatureFlagClient(config)

    # Load users
    users = load_users()

    # Evaluate flags for each user
    print("\nEvaluating 'new-checkout-flow' for users:")
    print("-" * 60)

    for user in users[:5]:  # First 5 users
        result = client.evaluate("new-checkout-flow", user, default="v1")
        print(f"  {user['name']:20} | plan={user['plan']:12} | "
              f"value={result.value!r:5} | reason={result.reason.value}")

        if result.matched_rule:
            print(f"    → Matched rule: {result.matched_rule.rule_name}")


def demo_typed_variations():
    """Demo typed variation methods."""
    print("\n" + "=" * 60)
    print("DEMO: Typed Variation Methods")
    print("=" * 60)

    config = load_config("ecommerce.json")
    client = FeatureFlagClient(config)
    users = load_users()

    user = users[0]  # First user

    print(f"\nUser: {user['name']} (plan: {user['plan']})")
    print("-" * 60)

    # Boolean variation
    one_click = client.bool_variation("one-click-purchase", user, default=False)
    print(f"  one-click-purchase (bool): {one_click}")

    # String variation
    checkout = client.string("new-checkout-flow", user, default="v1")
    print(f"  new-checkout-flow (string): {checkout}")

    # Integer variation
    threshold = client.int("free-shipping-threshold", user, default=50)
    print(f"  free-shipping-threshold (int): ${threshold}")

    # JSON variation
    recs = client.json("product-recommendations", user, default={})
    print(f"  product-recommendations (json): {recs}")


def demo_segment_evaluation():
    """Demo segment-based evaluation."""
    print("\n" + "=" * 60)
    print("DEMO: Segment-Based Evaluation")
    print("=" * 60)

    config = load_config("saas-platform.yaml")
    client = FeatureFlagClient(config)
    users = load_users()

    print("\nChecking segment membership:")
    print("-" * 60)

    for user in users:
        is_beta = client.is_user_in_segment("beta-users", user)
        if is_beta:
            print(f"  {user['name']:20} is in beta-users segment")

    print("\nEvaluating 'ai-assistant' (beta users only):")
    print("-" * 60)

    for user in users:
        result = client.evaluate("ai-assistant", user, default=False)
        if result.value:
            print(f"  {user['name']:20} | AI Assistant: ENABLED")


def demo_audit_logging():
    """Demo audit logging."""
    print("\n" + "=" * 60)
    print("DEMO: Audit Logging")
    print("=" * 60)

    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        logs_dir = Path(tmpdir) / "logs"
        logs_dir.mkdir()

        # Create client with audit logging
        config = load_config("ecommerce.json")
        client = FeatureFlagClient(config, logs_dir=logs_dir)
        users = load_users()

        print("\nEvaluating flags with audit logging...")
        print("-" * 60)

        # Evaluate flags for all users
        for user in users:
            client.bool_variation("new-checkout-flow", user, default="v1")
            client.bool_variation("one-click-purchase", user, default=False)

        # Check audit logs
        logger = AuditLogger(logs_dir, project=config.project)
        events = logger.read_events(event_types=["evaluation"])

        print(f"\nLogged {len(events)} evaluation events")

        # Show summary
        replay = AuditReplay(logger)
        summary = replay.get_evaluation_summary()

        print(f"\nEvaluation Summary:")
        print(f"  Total evaluations: {summary['total_evaluations']}")

        for flag_key, stats in summary["flags"].items():
            print(f"\n  {flag_key}:")
            print(f"    Count: {stats['count']}")
            print(f"    Reasons: {stats['reasons']}")


def demo_replay():
    """Demo replay functionality."""
    print("\n" + "=" * 60)
    print("DEMO: Replay Evaluations")
    print("=" * 60)

    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        logs_dir = Path(tmpdir) / "logs"
        logs_dir.mkdir()

        # Create client and log some evaluations
        config = load_config("ecommerce.json")
        client = FeatureFlagClient(config, logs_dir=logs_dir)
        users = load_users()

        print("\nLogging evaluations...")
        for user in users[:5]:
            client.evaluate("new-checkout-flow", user, default="v1")

        # Replay evaluations
        logger = AuditLogger(logs_dir, project=config.project)
        replay = AuditReplay(logger)

        print("\nReplaying evaluations:")
        print("-" * 60)

        results = replay.replay_flag_evaluations("new-checkout-flow", config)

        for result in results:
            status = "✓" if result.matches else "✗"
            print(f"  {status} {result.original_event.user_context.get('user_id', 'unknown'):15} | "
                  f"original={result.original_value!r:5} | replayed={result.replayed_value!r:5}")

        # Verify integrity
        print("\nVerifying integrity...")
        integrity = replay.verify_replay_integrity(config)
        print(f"  Matches: {integrity['matches']}/{integrity['total_evaluations']}")
        print(f"  Mismatches: {integrity['mismatches']}")


def demo_environment_overrides():
    """Demo environment-specific overrides."""
    print("\n" + "=" * 60)
    print("DEMO: Environment Overrides")
    print("=" * 60)

    config = load_config("saas-platform.yaml")
    users = load_users()
    user = users[0]

    print(f"\nUser: {user['name']} (plan: {user['plan']})")
    print("-" * 60)

    # Evaluate in different environments
    environments = ["development", "staging", "production"]

    for env in environments:
        client = FeatureFlagClient(config, environment=env)
        result = client.evaluate("new-dashboard", user, default="v1")
        print(f"  {env:15} | new-dashboard = {result.value!r}")

        # Check AI assistant (disabled in production)
        ai_result = client.evaluate("ai-assistant", user, default=False)
        print(f"  {env:15} | ai-assistant = {ai_result.value}")


def main():
    """Run all demos."""
    print("\n" + "=" * 60)
    print("SaasSim Demo Script")
    print("=" * 60)

    try:
        demo_basic_evaluation()
        demo_typed_variations()
        demo_segment_evaluation()
        demo_audit_logging()
        demo_replay()
        demo_environment_overrides()

        print("\n" + "=" * 60)
        print("Demo completed successfully!")
        print("=" * 60)

    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
