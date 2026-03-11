# SaasSim

**Offline SaaS simulator for feature-flag service**

SaasSim is a Python library and CLI tool for simulating feature flag services locally without requiring external dependencies or network connectivity. It's designed for development, testing, and CI/CD environments where you need predictable, controllable feature flag behavior.

## Features

- 🚀 **Offline-first**: No external service dependencies required
- 🎯 **Simple CLI**: Easy-to-use command-line interface
- ⚙️ **Configurable**: YAML/JSON-based configuration for feature flags
- 🔧 **Extensible**: Python API for programmatic control
- 🧪 **Test-friendly**: Perfect for unit and integration testing
- 📦 **Versioned Store**: Track configuration changes with full version history
- 📝 **Audit Logging**: Append-only audit logs for evaluations and config changes
- 🔄 **Replay Capability**: Replay historical evaluations for testing

## Installation

```bash
# Install from source
pip install -e .

# Install with development dependencies
pip install -e ".[dev]"
```

## Quick Start

### Initialize a project

```bash
# Create a new project with default configuration
saassim init

# Create with a custom name
saassim init --name my-project

# Create with YAML format
saassim init --format yaml
```

### Manage Configuration

```bash
# Load configuration from file
saassim config load config.json

# Show current configuration
saassim config show

# Show as JSON
saassim config show --format json

# Validate configuration
saassim config validate config.json
```

### Manage Feature Flags

```bash
# List all flags
saassim flag list

# List only enabled flags
saassim flag list --enabled

# Get flag details
saassim flag get my-feature

# Enable/disable a flag
saassim flag enable my-feature
saassim flag disable my-feature

# Create a new flag
saassim flag create new-feature --name "New Feature" --type boolean

# Update flag properties
saassim flag set my-feature --name "Updated Name" --description "New description"

# Delete a flag
saassim flag delete old-feature --force
```

### Evaluate Flags

```bash
# Evaluate a flag for a user
saassim eval my-feature --user-id user123

# Evaluate with user attributes
saassim eval my-feature --user-id user123 --attr country:US --attr beta:true

# Evaluate with JSON output
saassim eval my-feature --user-id user123 --json

# Evaluate with audit logging
saassim eval my-feature --user-id user123 --audit
```

### View Audit Logs

```bash
# View recent audit log entries
saassim audit log

# Filter by flag
saassim audit log --flag my-feature

# Filter by event type
saassim audit log --type evaluation

# Filter by time
saassim audit log --since 1h
saassim audit log --since 2024-01-01

# View evaluation summary
saassim audit summary

# Clear audit logs
saassim audit clear --force
```

### Replay Evaluations

```bash
# Replay all evaluations
saassim replay

# Replay for a specific flag
saassim replay --flag my-feature

# Verify replay integrity
saassim replay --verify
```

### Manage Segments

```bash
# List all segments
saassim segment list

# Get segment details
saassim segment get beta-users

# Check if user is in segment
saassim segment check beta-users --user-id user123 --attr beta:true
```

## Python API

### Basic Usage

```python
from saassim.engine import FeatureFlagClient
from saassim.models import FlagConfig, Flag

# Create configuration
config = FlagConfig(
    project="my-app",
    flags={
        "new-feature": Flag(
            key="new-feature",
            name="New Feature",
            enabled=True,
            default_variation=True,
        ),
    },
)

# Create client
client = FeatureFlagClient(config)

# Evaluate flag
user = {"user_id": "user123", "country": "US"}
result = client.evaluate("new-feature", user, default=False)

print(f"Value: {result.value}")
print(f"Reason: {result.reason}")
```

### Typed Variations

```python
# Boolean variation
enabled = client.bool_variation("new-feature", user, default=False)

# String variation
theme = client.string("theme", user, default="light")

# Integer variation
limit = client.int("rate-limit", user, default=100)

# Float variation
threshold = client.float("threshold", user, default=0.5)

# JSON variation
config = client.json("feature-config", user, default={})

# Generic variation
value = client.variation("my-flag", user, default="default")
```

### Evaluation with Reasoning

```python
from saassim.engine import EvaluationReason

result = client.evaluate("my-feature", user, default=False)

# Check the reason
if result.reason == EvaluationReason.RULE_MATCH:
    print(f"Matched rule: {result.matched_rule.rule_name}")
elif result.reason == EvaluationReason.SEGMENT_MATCH:
    print(f"Matched segment: {result.matched_segment.segment_name}")
elif result.reason == EvaluationReason.ROLLOUT:
    print(f"Rollout percentage: {result.match_detail.rollout_percentage}")
```

### Flag with Targeting Rules

```python
from saassim.models import Flag, Rule, RuleCondition, Operator

flag = Flag(
    key="premium-feature",
    name="Premium Feature",
    enabled=True,
    rules=[
        Rule(
            name="US Premium Users",
            conditions=[
                RuleCondition(attribute="country", operator=Operator.EQ, value="US"),
                RuleCondition(attribute="plan", operator=Operator.IN, value=["premium", "enterprise"]),
            ],
            variation=True,
        ),
        Rule(
            name="Beta Users",
            segment="beta-users",
            variation=True,
        ),
    ],
    default_variation=False,
)
```

### Segments

```python
from saassim.models import Segment, SegmentRule, Operator

segment = Segment(
    key="beta-users",
    name="Beta Users",
    rules=[
        SegmentRule(attribute="beta", operator=Operator.IS_TRUE),
    ],
)

# Segment with match_all (AND logic)
enterprise = Segment(
    key="enterprise",
    name="Enterprise",
    match_all=True,
    rules=[
        SegmentRule(attribute="plan", operator=Operator.EQ, value="enterprise"),
        SegmentRule(attribute="company_size", operator=Operator.GTE, value=100),
    ],
)
```

### Rollout Strategies

```python
from saassim.models import Flag, RolloutStrategy, Variation

flag = Flag(
    key="gradual-rollout",
    name="Gradual Rollout",
    enabled=True,
    variations=[
        Variation(value=True, weight=100),
        Variation(value=False, weight=0),
    ],
    rollout=RolloutStrategy(
        percentage=50,  # 50% of users
        bucket_by="user_id",
        seed=42,  # Optional seed for consistent bucketing
    ),
    default_variation=False,
)
```

### Versioned Store

```python
from saassim.models import VersionedStore, FlagConfig, Flag

# Create store
store = VersionedStore()

# Save configuration
config = FlagConfig(project="my-app")
config.flags["feature-a"] = Flag(key="feature-a", name="Feature A")
snapshot = store.save(config, "Add feature A")
print(f"Created version {snapshot.version}")

# Load latest configuration
current = store.load()

# Load specific version
old_config = store.load(version=1)

# List all versions
for info in store.list_versions():
    print(f"v{info.version}: {info.message}")

# Rollback to previous version
store.rollback(1)

# Compare versions
changes = store.diff(1, 2)
print(f"Flags added: {changes['flags_added']}")
```

### Audit Logging

```python
from saassim.engine import FeatureFlagClient
from saassim.audit import AuditLogger, AuditReplay
from saassim.models import FlagConfig

# Create client with audit logging
config = FlagConfig(project="my-app")
client = FeatureFlagClient(config, logs_dir="logs")

# Evaluations are automatically logged
for i in range(10):
    user = {"user_id": f"user-{i}"}
    client.bool_variation("my-feature", user, default=False)

# Read audit logs
logger = AuditLogger("logs", project="my-app")
events = logger.read_events(event_types=["evaluation"])

# Replay evaluations
replay = AuditReplay(logger)
results = replay.replay_all_evaluations(config)
for r in results:
    if not r.matches:
        print(f"Mismatch: {r.differences}")

# Get evaluation summary
summary = replay.get_evaluation_summary()
print(f"Total evaluations: {summary['total_evaluations']}")
```

### Audit Logging with Store

```python
from saassim.audit import AuditLogger
from saassim.models import VersionedStore, FlagConfig

# Create logger
logger = AuditLogger("logs", project="my-app")

# Create store with audit logging
store = VersionedStore(audit_logger=logger)

# All config changes are logged
config = FlagConfig(project="my-app")
store.save(config, "Initial config")

# Rollbacks are also logged
store.rollback(1)
```

## Configuration Reference

### Flag Configuration

```json
{
  "project": "my-app",
  "flags": {
    "my-feature": {
      "key": "my-feature",
      "name": "My Feature",
      "description": "A feature flag",
      "enabled": true,
      "variations": [
        {"value": true, "weight": 50},
        {"value": false, "weight": 50}
      ],
      "rules": [
        {
          "name": "Beta Users",
          "segment": "beta-users",
          "variation": true,
          "enabled": true
        }
      ],
      "default_variation": false,
      "rollout": {
        "percentage": 50,
        "bucket_by": "user_id",
        "seed": 42
      },
      "tags": ["beta", "experimental"]
    }
  },
  "segments": {
    "beta-users": {
      "key": "beta-users",
      "name": "Beta Users",
      "rules": [
        {"attribute": "beta", "operator": "is_true"}
      ],
      "match_all": false
    }
  },
  "environments": {
    "production": {
      "key": "production",
      "name": "Production",
      "flag_overrides": {
        "my-feature": {"enabled": false}
      }
    }
  }
}
```

### Operators

| Operator | Description | Example |
|----------|-------------|---------|
| `eq` | Equal | `country eq "US"` |
| `ne` | Not equal | `country ne "US"` |
| `gt` | Greater than | `age gt 18` |
| `gte` | Greater than or equal | `age gte 18` |
| `lt` | Less than | `age lt 65` |
| `lte` | Less than or equal | `age lte 65` |
| `contains` | String contains | `email contains "@"` |
| `starts_with` | String starts with | `name starts_with "Dr."` |
| `ends_with` | String ends with | `email ends_with "@company.com"` |
| `matches` | Regex match | `phone matches "^\\d{10}$"` |
| `in` | Value in list | `country in ["US", "CA", "UK"]` |
| `not_in` | Value not in list | `country not_in ["blocked"]` |
| `is_true` | Boolean is true | `beta is_true` |
| `is_false` | Boolean is false | `beta is_false` |
| `is_null` | Value is null | `deleted_at is_null` |
| `is_not_null` | Value is not null | `email is_not_null` |

## Examples

See the `examples/` directory for complete configuration examples:

- `examples/basic.json` - Simple boolean flags
- `examples/complete.yaml` - Full configuration with rules, segments, and environments
- `examples/ecommerce.json` - E-commerce feature flags
- `examples/saas-platform.yaml` - SaaS platform feature flags

## Project Structure

```
saassim/
├── docs/
│   └── schema.md           # JSON schema documentation
├── examples/
│   ├── basic.json          # Basic configuration example
│   ├── complete.yaml       # Complete configuration example
│   ├── ecommerce.json      # E-commerce example
│   └── saas-platform.yaml  # SaaS platform example
├── src/saassim/
│   ├── __init__.py         # Package initialization
│   ├── cli.py              # CLI entrypoint
│   ├── engine/
│   │   ├── __init__.py     # Engine exports
│   │   ├── client.py       # Feature flag client
│   │   ├── engine.py       # Flag evaluation engine
│   │   └── reasoning.py    # Evaluation reasoning models
│   ├── audit/
│   │   ├── __init__.py     # Audit exports
│   │   ├── events.py       # Audit event models
│   │   ├── logger.py       # JSONL audit logger
│   │   └── replay.py       # Replay functionality
│   └── models/
│       ├── __init__.py     # Model exports
│       ├── base.py         # Core configuration models
│       └── store.py        # Versioned store
├── tests/
│   ├── test_cli.py         # CLI tests
│   ├── test_models.py      # Model tests
│   ├── test_store.py       # Store tests
│   ├── test_engine.py      # Engine tests
│   ├── test_client.py      # Client tests
│   └── test_audit.py       # Audit tests
├── pyproject.toml          # Project configuration
└── README.md               # This file
```

## Development

### Setup

```bash
# Clone the repository
git clone https://github.com/example/saassim.git
cd saassim

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install in development mode
pip install -e ".[dev]"
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src/saassim

# Run specific test file
pytest tests/test_engine.py -v
```

### Code Quality

```bash
# Run linter
ruff check src/

# Format code
ruff format src/

# Run type checker
mypy src/
```

## License

MIT License
