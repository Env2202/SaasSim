"""Base configuration models for feature flags, segments, rules, and environments.

This module defines the core data models for the SaasSim feature flag service.
All models use Pydantic v2 for validation and serialization.

Example configuration structure:

    {
        "version": "1.0",
        "flags": {
            "my-feature": {
                "key": "my-feature",
                "name": "My Feature",
                "description": "A sample feature flag",
                "enabled": true,
                "variations": [
                    {"value": true, "weight": 50},
                    {"value": false, "weight": 50}
                ],
                "rules": [],
                "rollout": {"percentage": 100}
            }
        },
        "segments": {
            "beta-users": {
                "key": "beta-users",
                "name": "Beta Users",
                "description": "Users in the beta program",
                "rules": [
                    {"attribute": "beta", "operator": "is_true"}
                ]
            }
        },
        "environments": {
            "production": {
                "key": "production",
                "name": "Production",
                "flags": {}
            }
        }
    }
"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class VariationType(str, Enum):
    """Type of variation value."""

    BOOLEAN = "boolean"
    STRING = "string"
    NUMBER = "number"
    JSON = "json"


class Operator(str, Enum):
    """Operators for rule conditions.

    Comparison operators:
    - eq: Equals (string or number)
    - ne: Not equals
    - gt: Greater than (number)
    - gte: Greater than or equal (number)
    - lt: Less than (number)
    - lte: Less than or equal (number)

    String operators:
    - contains: String contains
    - starts_with: String starts with
    - ends_with: String ends with
    - matches: Regex match

    Array operators:
    - in: Value is in array
    - not_in: Value is not in array

    Boolean operators:
    - is_true: Value is true
    - is_false: Value is false

    Null operators:
    - is_null: Value is null/None
    - is_not_null: Value is not null
    """

    # Comparison
    EQ = "eq"
    NE = "ne"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"

    # String
    CONTAINS = "contains"
    STARTS_WITH = "starts_with"
    ENDS_WITH = "ends_with"
    MATCHES = "matches"

    # Array
    IN = "in"
    NOT_IN = "not_in"

    # Boolean
    IS_TRUE = "is_true"
    IS_FALSE = "is_false"

    # Null
    IS_NULL = "is_null"
    IS_NOT_NULL = "is_not_null"


class Variation(BaseModel):
    """A variation represents a possible value for a feature flag.

    Attributes:
        value: The value of this variation (boolean, string, number, or JSON).
        weight: The percentage weight for this variation (0-100).
        description: Optional description of this variation.

    Example:
        ```json
        {"value": true, "weight": 50, "description": "Enable feature"}
        ```
    """

    value: Any = Field(description="The value of this variation")
    weight: int = Field(default=100, ge=0, le=100, description="Percentage weight (0-100)")
    description: str | None = Field(default=None, description="Optional description")


class RolloutStrategy(BaseModel):
    """Rollout strategy for gradual feature release.

    Attributes:
        percentage: Percentage of users to include (0-100).
        bucket_by: Attribute to use for bucketing users (default: user_id).
        seed: Optional seed for consistent bucketing.

    Example:
        ```json
        {"percentage": 50, "bucket_by": "user_id"}
        ```
    """

    percentage: int = Field(default=100, ge=0, le=100, description="Rollout percentage")
    bucket_by: str = Field(default="user_id", description="Attribute for bucketing")
    seed: int | None = Field(default=None, description="Optional seed for bucketing")


class RuleCondition(BaseModel):
    """A single condition within a rule.

    Conditions evaluate user attributes against expected values using operators.

    Attributes:
        attribute: The user attribute to evaluate (e.g., "user_id", "country", "email").
        operator: The comparison operator to use.
        value: The expected value to compare against (not needed for some operators).

    Example:
        ```json
        {"attribute": "country", "operator": "in", "value": ["US", "CA", "UK"]}
        ```
    """

    attribute: str = Field(description="User attribute to evaluate")
    operator: Operator = Field(description="Comparison operator")
    value: Any = Field(
        default=None,
        description="Expected value (not needed for is_true, is_false, is_null, is_not_null)",
    )


class Rule(BaseModel):
    """A targeting rule that determines which variation to serve.

    Rules are evaluated in order. The first matching rule determines the variation.

    Attributes:
        name: Human-readable name for this rule.
        conditions: List of conditions (AND logic - all must match).
        variation: The variation value to serve when this rule matches.
        segment: Segment key to match (alternative to conditions).
        enabled: Whether this rule is active.

    Example:
        ```json
        {
            "name": "Beta users get true",
            "segment": "beta-users",
            "variation": true
        }
        ```

        Or with conditions:
        ```json
        {
            "name": "US users",
            "conditions": [
                {"attribute": "country", "operator": "eq", "value": "US"}
            ],
            "variation": true
        }
        ```
    """

    name: str = Field(description="Human-readable rule name")
    conditions: list[RuleCondition] = Field(
        default_factory=list, description="Conditions (AND logic)"
    )
    variation: Any = Field(description="Variation value to serve")
    segment: str | None = Field(default=None, description="Segment key to match")
    enabled: bool = Field(default=True, description="Whether rule is active")


class Flag(BaseModel):
    """A feature flag configuration.

    Feature flags control the behavior of features in your application.
    They can be simple on/off toggles or complex multi-variate flags
    with targeting rules and gradual rollouts.

    Attributes:
        key: Unique identifier for this flag.
        name: Human-readable name.
        description: Optional description of this flag.
        enabled: Whether the flag is globally enabled.
        variation_type: Type of variations (boolean, string, number, json).
        variations: List of possible variations with weights.
        rules: Targeting rules for specific user segments.
        default_variation: The default variation when no rules match.
        rollout: Rollout strategy for gradual release.
        created_at: Creation timestamp (ISO 8601).
        updated_at: Last update timestamp (ISO 8601).
        tags: Optional tags for categorization.

    Example:
        ```json
        {
            "key": "new-checkout",
            "name": "New Checkout Flow",
            "description": "Enable the new checkout experience",
            "enabled": true,
            "variation_type": "boolean",
            "variations": [
                {"value": true, "weight": 50},
                {"value": false, "weight": 50}
            ],
            "rules": [
                {
                    "name": "Beta users",
                    "segment": "beta-users",
                    "variation": true
                }
            ],
            "default_variation": false,
            "rollout": {"percentage": 100},
            "tags": ["checkout", "experiment"]
        }
        ```
    """

    key: str = Field(description="Unique flag identifier")
    name: str = Field(description="Human-readable name")
    description: str | None = Field(default=None, description="Flag description")
    enabled: bool = Field(default=True, description="Whether flag is enabled")
    variation_type: VariationType = Field(
        default=VariationType.BOOLEAN, description="Type of variations"
    )
    variations: list[Variation] = Field(
        default_factory=lambda: [Variation(value=True), Variation(value=False)],
        description="Possible variations",
    )
    rules: list[Rule] = Field(default_factory=list, description="Targeting rules")
    default_variation: Any = Field(default=False, description="Default variation")
    rollout: RolloutStrategy | None = Field(default=None, description="Rollout strategy")
    created_at: str | None = Field(default=None, description="Creation timestamp (ISO 8601)")
    updated_at: str | None = Field(default=None, description="Update timestamp (ISO 8601)")
    tags: list[str] = Field(default_factory=list, description="Tags for categorization")

    @field_validator("key")
    @classmethod
    def validate_key(cls, v: str) -> str:
        """Validate flag key format."""
        if not v:
            raise ValueError("Flag key cannot be empty")
        if not all(c.isalnum() or c in "-_" for c in v):
            raise ValueError(
                "Flag key must contain only alphanumeric characters, hyphens, and underscores"
            )
        return v


class SegmentRule(BaseModel):
    """A rule within a segment definition.

    Segment rules define conditions for user membership in a segment.

    Attributes:
        attribute: User attribute to evaluate.
        operator: Comparison operator.
        value: Expected value.
        negate: If True, negate the condition result.

    Example:
        ```json
        {
            "attribute": "email",
            "operator": "ends_with",
            "value": "@company.com"
        }
        ```
    """

    attribute: str = Field(description="User attribute to evaluate")
    operator: Operator = Field(description="Comparison operator")
    value: Any = Field(default=None, description="Expected value")
    negate: bool = Field(default=False, description="Negate the condition")


class Segment(BaseModel):
    """A user segment for targeting.

    Segments group users based on shared attributes or behaviors.
    They can be referenced by multiple flags for consistent targeting.

    Attributes:
        key: Unique identifier for this segment.
        name: Human-readable name.
        description: Optional description.
        rules: List of rules (OR logic - any rule matches).
        match_all: If True, all rules must match (AND logic).
        created_at: Creation timestamp (ISO 8601).
        updated_at: Last update timestamp (ISO 8601).
        tags: Optional tags for categorization.

    Example:
        ```json
        {
            "key": "enterprise-users",
            "name": "Enterprise Users",
            "description": "Users on enterprise plans",
            "rules": [
                {"attribute": "plan", "operator": "in", "value": ["enterprise", "business"]},
                {"attribute": "company_size", "operator": "gte", "value": 100}
            ],
            "match_all": true,
            "tags": ["enterprise", "b2b"]
        }
        ```
    """

    key: str = Field(description="Unique segment identifier")
    name: str = Field(description="Human-readable name")
    description: str | None = Field(default=None, description="Segment description")
    rules: list[SegmentRule] = Field(default_factory=list, description="Segment rules")
    match_all: bool = Field(
        default=False, description="If True, all rules must match (AND logic)"
    )
    created_at: str | None = Field(default=None, description="Creation timestamp (ISO 8601)")
    updated_at: str | None = Field(default=None, description="Update timestamp (ISO 8601)")
    tags: list[str] = Field(default_factory=list, description="Tags for categorization")

    @field_validator("key")
    @classmethod
    def validate_key(cls, v: str) -> str:
        """Validate segment key format."""
        if not v:
            raise ValueError("Segment key cannot be empty")
        if not all(c.isalnum() or c in "-_" for c in v):
            raise ValueError(
                "Segment key must contain only alphanumeric characters, hyphens, and underscores"
            )
        return v


class Environment(BaseModel):
    """An environment configuration (e.g., production, staging, development).

    Environments allow different flag configurations across deployment stages.

    Attributes:
        key: Unique identifier for this environment.
        name: Human-readable name.
        description: Optional description.
        flag_overrides: Per-environment flag overrides.
        enabled: Whether this environment is active.

    Example:
        ```json
        {
            "key": "production",
            "name": "Production",
            "description": "Production environment",
            "flag_overrides": {
                "new-feature": {"enabled": false}
            }
        }
        ```
    """

    key: str = Field(description="Unique environment identifier")
    name: str = Field(description="Human-readable name")
    description: str | None = Field(default=None, description="Environment description")
    flag_overrides: dict[str, dict[str, Any]] = Field(
        default_factory=dict, description="Per-flag overrides"
    )
    enabled: bool = Field(default=True, description="Whether environment is active")

    @field_validator("key")
    @classmethod
    def validate_key(cls, v: str) -> str:
        """Validate environment key format."""
        if not v:
            raise ValueError("Environment key cannot be empty")
        if not all(c.isalnum() or c in "-_" for c in v):
            raise ValueError(
                "Environment key must contain only alphanumeric characters, "
                "hyphens, and underscores"
            )
        return v


class FlagConfig(BaseModel):
    """Complete feature flag configuration.

    This is the root configuration model containing all flags, segments,
    and environments for a project.

    Attributes:
        version: Configuration schema version.
        project: Project name/identifier.
        flags: Dictionary of flag key to Flag configuration.
        segments: Dictionary of segment key to Segment configuration.
        environments: Dictionary of environment key to Environment configuration.
        metadata: Additional metadata about this configuration.

    Example:
        ```json
        {
            "version": "1.0",
            "project": "my-app",
            "flags": {
                "new-feature": {
                    "key": "new-feature",
                    "name": "New Feature",
                    "enabled": true
                }
            },
            "segments": {
                "beta-users": {
                    "key": "beta-users",
                    "name": "Beta Users",
                    "rules": [{"attribute": "beta", "operator": "is_true"}]
                }
            },
            "environments": {
                "production": {
                    "key": "production",
                    "name": "Production"
                }
            }
        }
        ```
    """

    version: str = Field(default="1.0", description="Configuration schema version")
    project: str = Field(description="Project name/identifier")
    flags: dict[str, Flag] = Field(default_factory=dict, description="Feature flags")
    segments: dict[str, Segment] = Field(default_factory=dict, description="User segments")
    environments: dict[str, Environment] = Field(
        default_factory=dict, description="Environments"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Additional metadata"
    )


class SegmentConfig(BaseModel):
    """Segment-only configuration for importing/exporting segments.

    Use this when you want to manage segments separately from flags.

    Attributes:
        version: Configuration schema version.
        segments: Dictionary of segment key to Segment configuration.
    """

    version: str = Field(default="1.0", description="Configuration schema version")
    segments: dict[str, Segment] = Field(default_factory=dict, description="User segments")


class EnvironmentConfig(BaseModel):
    """Environment-only configuration for importing/exporting environments.

    Attributes:
        version: Configuration schema version.
        environments: Dictionary of environment key to Environment configuration.
    """

    version: str = Field(default="1.0", description="Configuration schema version")
    environments: dict[str, Environment] = Field(
        default_factory=dict, description="Environments"
    )
