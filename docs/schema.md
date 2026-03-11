# SaasSim Configuration Schema

This document describes the JSON schema for SaasSim configuration files.

## Overview

SaasSim uses a hierarchical configuration model with the following main components:

- **Flags**: Feature flags that control feature behavior
- **Segments**: User segments for targeting
- **Rules**: Targeting rules that determine which variation to serve
- **Environments**: Deployment environments with flag overrides

## Schema Version

Current schema version: `1.0`

## Root Configuration

```json
{
  "version": "1.0",
  "project": "my-app",
  "flags": { ... },
  "segments": { ... },
  "environments": { ... },
  "metadata": { ... }
}
```

### Properties

| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `version` | string | No | Schema version (default: "1.0") |
| `project` | string | Yes | Project identifier |
| `flags` | object | No | Dictionary of flag key to Flag |
| `segments` | object | No | Dictionary of segment key to Segment |
| `environments` | object | No | Dictionary of environment key to Environment |
| `metadata` | object | No | Additional metadata |

---

## Flag

A feature flag configuration.

### Properties

| Property | Type | Required | Default | Description |
|----------|------|----------|---------|-------------|
| `key` | string | Yes | - | Unique identifier (alphanumeric, hyphens, underscores) |
| `name` | string | Yes | - | Human-readable name |
| `description` | string | No | null | Description of the flag |
| `enabled` | boolean | No | true | Whether the flag is globally enabled |
| `variation_type` | enum | No | "boolean" | Type: "boolean", "string", "number", "json" |
| `variations` | array | No | [true, false] | List of possible variations |
| `rules` | array | No | [] | Targeting rules |
| `default_variation` | any | No | false | Default variation when no rules match |
| `rollout` | object | No | null | Rollout strategy |
| `created_at` | string | No | null | ISO 8601 timestamp |
| `updated_at` | string | No | null | ISO 8601 timestamp |
| `tags` | array | No | [] | List of tags |

### Example: Simple Boolean Flag

```json
{
  "key": "new-feature",
  "name": "New Feature",
  "description": "Enable the new feature",
  "enabled": true
}
```

### Example: Multi-Variate Flag

```json
{
  "key": "button-color",
  "name": "Button Color",
  "variation_type": "string",
  "variations": [
    {"value": "blue", "weight": 50},
    {"value": "green", "weight": 30},
    {"value": "red", "weight": 20}
  ],
  "default_variation": "blue"
}
```

### Example: Flag with Targeting Rules

```json
{
  "key": "premium-feature",
  "name": "Premium Feature",
  "enabled": true,
  "rules": [
    {
      "name": "Beta users",
      "segment": "beta-users",
      "variation": true
    },
    {
      "name": "Enterprise customers",
      "conditions": [
        {"attribute": "plan", "operator": "eq", "value": "enterprise"}
      ],
      "variation": true
    }
  ],
  "default_variation": false
}
```

---

## Variation

A possible value for a feature flag.

### Properties

| Property | Type | Required | Default | Description |
|----------|------|----------|---------|-------------|
| `value` | any | Yes | - | The variation value |
| `weight` | integer | No | 100 | Percentage weight (0-100) |
| `description` | string | No | null | Description of this variation |

### Example

```json
{"value": true, "weight": 50, "description": "Enabled"}
```

---

## Rule

A targeting rule that determines which variation to serve.

### Properties

| Property | Type | Required | Default | Description |
|----------|------|----------|---------|-------------|
| `name` | string | Yes | - | Human-readable name |
| `conditions` | array | No | [] | List of conditions (AND logic) |
| `variation` | any | Yes | - | Variation to serve when matched |
| `segment` | string | No | null | Segment key to match |
| `enabled` | boolean | No | true | Whether rule is active |

### Example: Using Conditions

```json
{
  "name": "US and Canada users",
  "conditions": [
    {"attribute": "country", "operator": "in", "value": ["US", "CA"]}
  ],
  "variation": true
}
```

### Example: Using Segment

```json
{
  "name": "Beta users",
  "segment": "beta-users",
  "variation": true
}
```

---

## RuleCondition

A condition within a rule.

### Properties

| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `attribute` | string | Yes | User attribute to evaluate |
| `operator` | enum | Yes | Comparison operator |
| `value` | any | No | Expected value (not needed for some operators) |

### Operators

| Operator | Description | Example |
|----------|-------------|---------|
| `eq` | Equals | `{"attribute": "country", "operator": "eq", "value": "US"}` |
| `ne` | Not equals | `{"attribute": "country", "operator": "ne", "value": "US"}` |
| `gt` | Greater than | `{"attribute": "age", "operator": "gt", "value": 18}` |
| `gte` | Greater than or equal | `{"attribute": "age", "operator": "gte", "value": 18}` |
| `lt` | Less than | `{"attribute": "age", "operator": "lt", "value": 65}` |
| `lte` | Less than or equal | `{"attribute": "age", "operator": "lte", "value": 65}` |
| `contains` | String contains | `{"attribute": "email", "operator": "contains", "value": "@"}` |
| `starts_with` | String starts with | `{"attribute": "name", "operator": "starts_with", "value": "Dr."}` |
| `ends_with` | String ends with | `{"attribute": "email", "operator": "ends_with", "value": "@company.com"}` |
| `matches` | Regex match | `{"attribute": "phone", "operator": "matches", "value": "^\\d{10}$"}` |
| `in` | Value in array | `{"attribute": "country", "operator": "in", "value": ["US", "CA", "UK"]}` |
| `not_in` | Value not in array | `{"attribute": "country", "operator": "not_in", "value": ["blocked"]}` |
| `is_true` | Value is true | `{"attribute": "beta", "operator": "is_true"}` |
| `is_false` | Value is false | `{"attribute": "blocked", "operator": "is_false"}` |
| `is_null` | Value is null | `{"attribute": "deleted_at", "operator": "is_null"}` |
| `is_not_null` | Value is not null | `{"attribute": "email", "operator": "is_not_null"}` |

---

## RolloutStrategy

Strategy for gradual feature release.

### Properties

| Property | Type | Required | Default | Description |
|----------|------|----------|---------|-------------|
| `percentage` | integer | No | 100 | Percentage of users (0-100) |
| `bucket_by` | string | No | "user_id" | Attribute for bucketing |
| `seed` | integer | No | null | Seed for consistent bucketing |

### Example

```json
{
  "percentage": 50,
  "bucket_by": "user_id"
}
```

---

## Segment

A user segment for targeting.

### Properties

| Property | Type | Required | Default | Description |
|----------|------|----------|---------|-------------|
| `key` | string | Yes | - | Unique identifier |
| `name` | string | Yes | - | Human-readable name |
| `description` | string | No | null | Description |
| `rules` | array | No | [] | Segment rules (OR logic by default) |
| `match_all` | boolean | No | false | If true, all rules must match (AND) |
| `created_at` | string | No | null | ISO 8601 timestamp |
| `updated_at` | string | No | null | ISO 8601 timestamp |
| `tags` | array | No | [] | List of tags |

### Example: Beta Users Segment

```json
{
  "key": "beta-users",
  "name": "Beta Users",
  "description": "Users enrolled in the beta program",
  "rules": [
    {"attribute": "beta", "operator": "is_true"}
  ]
}
```

### Example: Enterprise Users Segment

```json
{
  "key": "enterprise-users",
  "name": "Enterprise Users",
  "rules": [
    {"attribute": "plan", "operator": "in", "value": ["enterprise", "business"]},
    {"attribute": "company_size", "operator": "gte", "value": 100}
  ],
  "match_all": true
}
```

---

## SegmentRule

A rule within a segment definition.

### Properties

| Property | Type | Required | Default | Description |
|----------|------|----------|---------|-------------|
| `attribute` | string | Yes | - | User attribute to evaluate |
| `operator` | enum | Yes | - | Comparison operator |
| `value` | any | No | null | Expected value |
| `negate` | boolean | No | false | Negate the condition |

### Example

```json
{
  "attribute": "email",
  "operator": "ends_with",
  "value": "@company.com",
  "negate": true
}
```

---

## Environment

An environment configuration.

### Properties

| Property | Type | Required | Default | Description |
|----------|------|----------|---------|-------------|
| `key` | string | Yes | - | Unique identifier |
| `name` | string | Yes | - | Human-readable name |
| `description` | string | No | null | Description |
| `flag_overrides` | object | No | {} | Per-flag overrides |
| `enabled` | boolean | No | true | Whether environment is active |

### Example

```json
{
  "key": "production",
  "name": "Production",
  "description": "Production environment",
  "flag_overrides": {
    "new-feature": {
      "enabled": false
    },
    "beta-feature": {
      "enabled": true,
      "rollout": {"percentage": 10}
    }
  }
}
```

---

## Complete Example

Here's a complete configuration file demonstrating all features:

```json
{
  "version": "1.0",
  "project": "my-saas-app",
  "flags": {
    "new-dashboard": {
      "key": "new-dashboard",
      "name": "New Dashboard",
      "description": "The redesigned dashboard experience",
      "enabled": true,
      "variation_type": "boolean",
      "variations": [
        {"value": true, "weight": 50, "description": "New dashboard"},
        {"value": false, "weight": 50, "description": "Old dashboard"}
      ],
      "rules": [
        {
          "name": "Beta users get new dashboard",
          "segment": "beta-users",
          "variation": true
        },
        {
          "name": "Enterprise users",
          "conditions": [
            {"attribute": "plan", "operator": "eq", "value": "enterprise"}
          ],
          "variation": true
        }
      ],
      "default_variation": false,
      "rollout": {
        "percentage": 25,
        "bucket_by": "user_id"
      },
      "tags": ["dashboard", "redesign"]
    },
    "pricing-page": {
      "key": "pricing-page",
      "name": "New Pricing Page",
      "enabled": true,
      "variation_type": "string",
      "variations": [
        {"value": "control", "weight": 50},
        {"value": "variant_a", "weight": 25},
        {"value": "variant_b", "weight": 25}
      ],
      "default_variation": "control",
      "tags": ["pricing", "experiment"]
    }
  },
  "segments": {
    "beta-users": {
      "key": "beta-users",
      "name": "Beta Users",
      "description": "Users in the beta program",
      "rules": [
        {"attribute": "beta", "operator": "is_true"}
      ],
      "tags": ["beta"]
    },
    "enterprise-users": {
      "key": "enterprise-users",
      "name": "Enterprise Users",
      "rules": [
        {"attribute": "plan", "operator": "in", "value": ["enterprise", "business"]},
        {"attribute": "company_size", "operator": "gte", "value": 100}
      ],
      "match_all": true,
      "tags": ["enterprise", "b2b"]
    },
    "us-users": {
      "key": "us-users",
      "name": "US Users",
      "rules": [
        {"attribute": "country", "operator": "eq", "value": "US"}
      ]
    }
  },
  "environments": {
    "development": {
      "key": "development",
      "name": "Development",
      "description": "Local development environment",
      "flag_overrides": {
        "new-dashboard": {"enabled": true}
      }
    },
    "staging": {
      "key": "staging",
      "name": "Staging",
      "description": "Staging environment",
      "flag_overrides": {
        "new-dashboard": {"rollout": {"percentage": 100}}
      }
    },
    "production": {
      "key": "production",
      "name": "Production",
      "description": "Production environment",
      "flag_overrides": {
        "new-dashboard": {"rollout": {"percentage": 10}}
      }
    }
  },
  "metadata": {
    "created_by": "saassim-cli",
    "created_at": "2024-01-15T10:30:00Z"
  }
}
```

---

## YAML Format

SaasSim also supports YAML configuration files:

```yaml
version: "1.0"
project: my-saas-app

flags:
  new-dashboard:
    key: new-dashboard
    name: New Dashboard
    description: The redesigned dashboard experience
    enabled: true
    variation_type: boolean
    variations:
      - value: true
        weight: 50
        description: New dashboard
      - value: false
        weight: 50
        description: Old dashboard
    rules:
      - name: Beta users get new dashboard
        segment: beta-users
        variation: true
    default_variation: false
    rollout:
      percentage: 25
      bucket_by: user_id
    tags:
      - dashboard
      - redesign

segments:
  beta-users:
    key: beta-users
    name: Beta Users
    description: Users in the beta program
    rules:
      - attribute: beta
        operator: is_true
    tags:
      - beta

environments:
  production:
    key: production
    name: Production
    description: Production environment
    flag_overrides:
      new-dashboard:
        enabled: true
        rollout:
          percentage: 10
```

---

## JSON Schema Export

You can export the full JSON schema programmatically:

```python
from saassim.models import FlagConfig

schema = FlagConfig.model_json_schema()
```

Or using the CLI:

```bash
saassim schema export
```
