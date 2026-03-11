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
saassim init
```

### Start the simulator

```bash
# Start on default port (8080)
saassim start

# Start on a custom port
saassim start --port 3000
```

### Manage feature flags

```bash
# Enable a feature flag
saassim flag my-feature --enabled

# Disable a feature flag
saassim flag my-feature --disabled
```

### Check version

```bash
saassim --version
```

## Configuration Models

SaasSim provides comprehensive Pydantic models for feature flag configuration:

### Core Models

- **Flag**: Feature flag with variations, rules, and rollout strategies
- **Segment**: User segments for targeting
- **Rule**: Targeting rules with conditions
- **Environment**: Deployment environments with flag overrides

### Example Configuration

```python
from saassim.models import Flag, FlagConfig, Segment, Environment

# Create a feature flag
flag = Flag(
    key="new-dashboard",
    name="New Dashboard",
    description="The redesigned dashboard experience",
    enabled=True,
    variations=[
        {"value": True, "weight": 50},
        {"value": False, "weight": 50}
    ],
    rules=[
        {
            "name": "Beta users",
            "segment": "beta-users",
            "variation": True
        }
    ],
    default_variation=False
)

# Create a segment
segment = Segment(
    key="beta-users",
    name="Beta Users",
    rules=[{"attribute": "beta", "operator": "is_true"}]
)

# Create complete configuration
config = FlagConfig(
    project="my-app",
    flags={"new-dashboard": flag},
    segments={"beta-users": segment},
    environments={
        "production": Environment(key="production", name="Production")
    }
)
```

### Versioned Store

Track configuration changes with full version history:

```python
from saassim.models import VersionedStore, FlagConfig

# Create store
store = VersionedStore()

# Save initial configuration
config = FlagConfig(project="my-app")
snapshot = store.save(config, "Initial configuration")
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

## How To

### Setting up a development environment

1. Clone the repository:
   ```bash
   git clone https://github.com/example/saassim.git
   cd saassim
   ```

2. Create a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. Install in development mode:
   ```bash
   pip install -e ".[dev]"
   ```

### Running tests

```bash
pytest
```

### Code quality

```bash
# Run linter
ruff check src/

# Run type checker
mypy src/
```

### Loading configuration from file

```python
from saassim.models import VersionedStore

store = VersionedStore()

# Load from JSON file
snapshot = store.load_from_file("config.json", "Loaded config")

# Load from YAML file
snapshot = store.load_from_file("config.yaml", "Loaded config")

# Export to file
store.save_to_file("output.json")
```

### Using the Python API

```python
from saassim import __version__
from saassim.models import Flag, FlagConfig, Operator, Rule, RuleCondition

# Create a flag with targeting rules
flag = Flag(
    key="premium-feature",
    name="Premium Feature",
    rules=[
        Rule(
            name="US Premium users",
            conditions=[
                RuleCondition(attribute="country", operator=Operator.EQ, value="US"),
                RuleCondition(attribute="plan", operator=Operator.IN, value=["premium", "enterprise"])
            ],
            variation=True
        )
    ],
    default_variation=False
)

# Export to JSON
config = FlagConfig(project="my-app", flags={"premium-feature": flag})
print(config.model_dump_json(indent=2))
```

## Documentation

- [Configuration Schema](docs/schema.md) - Complete JSON schema documentation
- [Examples](examples/) - Example configuration files

## Project Structure

```
saassim/
├── docs/
│   └── schema.md           # JSON schema documentation
├── examples/
│   ├── basic.json          # Basic configuration example
│   └── complete.yaml       # Complete configuration example
├── src/saassim/
│   ├── __init__.py         # Package initialization
│   ├── cli.py              # CLI entrypoint
│   └── models/
│       ├── __init__.py     # Model exports
│       ├── base.py         # Core configuration models
│       └── store.py        # Versioned store
├── tests/
│   ├── test_cli.py         # CLI tests
│   ├── test_models.py      # Model tests
│   └── test_store.py       # Store tests
├── pyproject.toml          # Project configuration
└── README.md               # This file
```

## License

MIT License

