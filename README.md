# SaasSim

**Offline SaaS simulator for feature-flag service**

SaasSim is a Python library and CLI tool for simulating feature flag services locally without requiring external dependencies or network connectivity. It's designed for development, testing, and CI/CD environments where you need predictable, controllable feature flag behavior.

## Features

- 🚀 **Offline-first**: No external service dependencies required
- 🎯 **Simple CLI**: Easy-to-use command-line interface
- ⚙️ **Configurable**: YAML-based configuration for feature flags
- 🔧 **Extensible**: Python API for programmatic control
- 🧪 **Test-friendly**: Perfect for unit and integration testing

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

### Using the Python API

```python
from saassim import __version__

print(f"SaasSim version: {__version__}")
```

## Project Structure

```
saassim/
├── src/saassim/       # Source code
│   ├── __init__.py    # Package initialization
│   └── cli.py         # CLI entrypoint
├── tests/             # Test suite
├── pyproject.toml     # Project configuration
└── README.md          # This file
```

## License

MIT License
