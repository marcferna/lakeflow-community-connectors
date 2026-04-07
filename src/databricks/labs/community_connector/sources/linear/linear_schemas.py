"""Schemas, metadata, and constants for the Linear connector."""

from pyspark.sql.types import (
    ArrayType,
    BooleanType,
    DoubleType,
    LongType,
    StringType,
    StructField,
    StructType,
)

# ── Constants ────────────────────────────────────────────────────────────────

GRAPHQL_ENDPOINT = "https://api.linear.app/graphql"
OAUTH_TOKEN_URL = "https://api.linear.app/oauth/token"

MAX_RETRIES = 5
INITIAL_BACKOFF = 2.0
REQUEST_TIMEOUT = 30
PAGE_SIZE = 50  # conservative default to stay within 10,000 complexity budget

# Tables with high-complexity queries (nested connections) need smaller page sizes
TABLE_PAGE_SIZE = {
    "projects": 25,  # teams, members, status sub-queries
    "issues": 50,    # labels, state, assignee sub-queries
}

SUPPORTED_TABLES = [
    "issues",
    "projects",
    "teams",
    "cycles",
    "comments",
    "users",
    "labels",
]

# Maps table name -> GraphQL top-level query field
QUERY_FIELD_MAP = {
    "issues": "issues",
    "projects": "projects",
    "teams": "teams",
    "cycles": "cycles",
    "comments": "comments",
    "users": "users",
    "labels": "issueLabels",
}

# ── Reusable nested structs ─────────────────────────────────────────────────

_USER_REF = StructType(
    [
        StructField("id", StringType(), nullable=True),
        StructField("name", StringType(), nullable=True),
        StructField("email", StringType(), nullable=True),
    ]
)

_TEAM_REF = StructType(
    [
        StructField("id", StringType(), nullable=True),
        StructField("name", StringType(), nullable=True),
        StructField("key", StringType(), nullable=True),
    ]
)

_LABEL_REF = StructType(
    [
        StructField("id", StringType(), nullable=True),
        StructField("name", StringType(), nullable=True),
        StructField("color", StringType(), nullable=True),
    ]
)

# ── Table schemas ────────────────────────────────────────────────────────────

ISSUES_SCHEMA = StructType(
    [
        StructField("id", StringType(), nullable=False),
        StructField("identifier", StringType(), nullable=True),
        StructField("number", DoubleType(), nullable=True),
        StructField("title", StringType(), nullable=True),
        StructField("description", StringType(), nullable=True),
        StructField("priority", LongType(), nullable=True),
        StructField("priorityLabel", StringType(), nullable=True),
        StructField("estimate", DoubleType(), nullable=True),
        StructField("dueDate", StringType(), nullable=True),
        StructField("sortOrder", DoubleType(), nullable=True),
        StructField("branchName", StringType(), nullable=True),
        StructField("trashed", BooleanType(), nullable=True),
        StructField("url", StringType(), nullable=True),
        StructField("createdAt", StringType(), nullable=True),
        StructField("updatedAt", StringType(), nullable=True),
        StructField("archivedAt", StringType(), nullable=True),
        StructField("startedAt", StringType(), nullable=True),
        StructField("completedAt", StringType(), nullable=True),
        StructField("canceledAt", StringType(), nullable=True),
        StructField("snoozedUntilAt", StringType(), nullable=True),
        StructField("triagedAt", StringType(), nullable=True),
        StructField(
            "state",
            StructType(
                [
                    StructField("id", StringType(), nullable=True),
                    StructField("name", StringType(), nullable=True),
                    StructField("type", StringType(), nullable=True),
                    StructField("color", StringType(), nullable=True),
                ]
            ),
            nullable=True,
        ),
        StructField("assignee", _USER_REF, nullable=True),
        StructField("creator", _USER_REF, nullable=True),
        StructField("team", _TEAM_REF, nullable=True),
        StructField(
            "project",
            StructType(
                [
                    StructField("id", StringType(), nullable=True),
                    StructField("name", StringType(), nullable=True),
                ]
            ),
            nullable=True,
        ),
        StructField(
            "cycle",
            StructType(
                [
                    StructField("id", StringType(), nullable=True),
                    StructField("number", DoubleType(), nullable=True),
                    StructField("name", StringType(), nullable=True),
                ]
            ),
            nullable=True,
        ),
        StructField("labels", ArrayType(_LABEL_REF), nullable=True),
        StructField(
            "parent",
            StructType(
                [
                    StructField("id", StringType(), nullable=True),
                    StructField("identifier", StringType(), nullable=True),
                    StructField("title", StringType(), nullable=True),
                ]
            ),
            nullable=True,
        ),
    ]
)

PROJECTS_SCHEMA = StructType(
    [
        StructField("id", StringType(), nullable=False),
        StructField("name", StringType(), nullable=True),
        StructField("description", StringType(), nullable=True),
        StructField("icon", StringType(), nullable=True),
        StructField("color", StringType(), nullable=True),
        StructField("slugId", StringType(), nullable=True),
        StructField("url", StringType(), nullable=True),
        StructField("progress", DoubleType(), nullable=True),
        StructField("health", StringType(), nullable=True),
        StructField("startDate", StringType(), nullable=True),
        StructField("targetDate", StringType(), nullable=True),
        StructField("createdAt", StringType(), nullable=True),
        StructField("updatedAt", StringType(), nullable=True),
        StructField("archivedAt", StringType(), nullable=True),
        StructField("completedAt", StringType(), nullable=True),
        StructField("canceledAt", StringType(), nullable=True),
        StructField("state", StringType(), nullable=True),
        StructField("lead", _USER_REF, nullable=True),
        StructField(
            "teams",
            ArrayType(
                StructType(
                    [
                        StructField("id", StringType(), nullable=True),
                        StructField("name", StringType(), nullable=True),
                    ]
                )
            ),
            nullable=True,
        ),
        StructField(
            "members",
            ArrayType(
                StructType(
                    [
                        StructField("id", StringType(), nullable=True),
                        StructField("name", StringType(), nullable=True),
                    ]
                )
            ),
            nullable=True,
        ),
        StructField(
            "status",
            StructType(
                [
                    StructField("id", StringType(), nullable=True),
                    StructField("name", StringType(), nullable=True),
                    StructField("type", StringType(), nullable=True),
                    StructField("color", StringType(), nullable=True),
                ]
            ),
            nullable=True,
        ),
    ]
)

TEAMS_SCHEMA = StructType(
    [
        StructField("id", StringType(), nullable=False),
        StructField("name", StringType(), nullable=True),
        StructField("description", StringType(), nullable=True),
        StructField("key", StringType(), nullable=True),
        StructField("icon", StringType(), nullable=True),
        StructField("color", StringType(), nullable=True),
        StructField("timezone", StringType(), nullable=True),
        StructField("private", BooleanType(), nullable=True),
        StructField("inviteHash", StringType(), nullable=True),
        StructField("createdAt", StringType(), nullable=True),
        StructField("updatedAt", StringType(), nullable=True),
        StructField("archivedAt", StringType(), nullable=True),
        StructField(
            "members",
            ArrayType(_USER_REF),
            nullable=True,
        ),
    ]
)

CYCLES_SCHEMA = StructType(
    [
        StructField("id", StringType(), nullable=False),
        StructField("number", DoubleType(), nullable=True),
        StructField("name", StringType(), nullable=True),
        StructField("description", StringType(), nullable=True),
        StructField("progress", DoubleType(), nullable=True),
        StructField("startsAt", StringType(), nullable=True),
        StructField("endsAt", StringType(), nullable=True),
        StructField("completedAt", StringType(), nullable=True),
        StructField("createdAt", StringType(), nullable=True),
        StructField("updatedAt", StringType(), nullable=True),
        StructField("archivedAt", StringType(), nullable=True),
        StructField("scopeHistory", ArrayType(DoubleType()), nullable=True),
        StructField("completedIssueCountHistory", ArrayType(DoubleType()), nullable=True),
        StructField("completedScopeHistory", ArrayType(DoubleType()), nullable=True),
        StructField("issueCountHistory", ArrayType(DoubleType()), nullable=True),
        StructField("team", _TEAM_REF, nullable=True),
    ]
)

COMMENTS_SCHEMA = StructType(
    [
        StructField("id", StringType(), nullable=False),
        StructField("body", StringType(), nullable=True),
        StructField("url", StringType(), nullable=True),
        StructField("createdAt", StringType(), nullable=True),
        StructField("updatedAt", StringType(), nullable=True),
        StructField("archivedAt", StringType(), nullable=True),
        StructField("editedAt", StringType(), nullable=True),
        StructField(
            "issue",
            StructType(
                [
                    StructField("id", StringType(), nullable=True),
                    StructField("identifier", StringType(), nullable=True),
                    StructField("title", StringType(), nullable=True),
                ]
            ),
            nullable=True,
        ),
        StructField("user", _USER_REF, nullable=True),
        StructField(
            "parent",
            StructType(
                [
                    StructField("id", StringType(), nullable=True),
                    StructField("body", StringType(), nullable=True),
                ]
            ),
            nullable=True,
        ),
    ]
)

USERS_SCHEMA = StructType(
    [
        StructField("id", StringType(), nullable=False),
        StructField("name", StringType(), nullable=True),
        StructField("displayName", StringType(), nullable=True),
        StructField("email", StringType(), nullable=True),
        StructField("avatarUrl", StringType(), nullable=True),
        StructField("active", BooleanType(), nullable=True),
        StructField("admin", BooleanType(), nullable=True),
        StructField("guest", BooleanType(), nullable=True),
        StructField("isMe", BooleanType(), nullable=True),
        StructField("timezone", StringType(), nullable=True),
        StructField("url", StringType(), nullable=True),
        StructField("createdAt", StringType(), nullable=True),
        StructField("updatedAt", StringType(), nullable=True),
        StructField("archivedAt", StringType(), nullable=True),
    ]
)

LABELS_SCHEMA = StructType(
    [
        StructField("id", StringType(), nullable=False),
        StructField("name", StringType(), nullable=True),
        StructField("description", StringType(), nullable=True),
        StructField("color", StringType(), nullable=True),
        StructField("createdAt", StringType(), nullable=True),
        StructField("updatedAt", StringType(), nullable=True),
        StructField("archivedAt", StringType(), nullable=True),
        StructField("team", _TEAM_REF, nullable=True),
        StructField("creator", _USER_REF, nullable=True),
        StructField(
            "parent",
            StructType(
                [
                    StructField("id", StringType(), nullable=True),
                    StructField("name", StringType(), nullable=True),
                ]
            ),
            nullable=True,
        ),
        StructField("children", ArrayType(_LABEL_REF), nullable=True),
    ]
)

# ── Lookup dicts ─────────────────────────────────────────────────────────────

TABLE_SCHEMAS = {
    "issues": ISSUES_SCHEMA,
    "projects": PROJECTS_SCHEMA,
    "teams": TEAMS_SCHEMA,
    "cycles": CYCLES_SCHEMA,
    "comments": COMMENTS_SCHEMA,
    "users": USERS_SCHEMA,
    "labels": LABELS_SCHEMA,
}

TABLE_METADATA = {
    "issues": {
        "primary_keys": ["id"],
        "cursor_field": "updatedAt",
        "ingestion_type": "cdc",
    },
    "projects": {
        "primary_keys": ["id"],
        "cursor_field": "updatedAt",
        "ingestion_type": "cdc",
    },
    "teams": {
        "primary_keys": ["id"],
        "cursor_field": "updatedAt",
        "ingestion_type": "cdc",
    },
    "cycles": {
        "primary_keys": ["id"],
        "cursor_field": "updatedAt",
        "ingestion_type": "cdc",
    },
    "comments": {
        "primary_keys": ["id"],
        "cursor_field": "updatedAt",
        "ingestion_type": "cdc",
    },
    "users": {
        "primary_keys": ["id"],
        "cursor_field": "updatedAt",
        "ingestion_type": "cdc",
    },
    "labels": {
        "primary_keys": ["id"],
        "cursor_field": "updatedAt",
        "ingestion_type": "cdc",
    },
}

# ── GraphQL query fragments ─────────────────────────────────────────────────

# Each table has a GraphQL node fragment and its top-level query field.
# The queries use orderBy: updatedAt and includeArchived: true for CDC.

ISSUES_FIELDS = """
    id
    identifier
    number
    title
    description
    priority
    priorityLabel
    estimate
    dueDate
    sortOrder
    branchName
    trashed
    url
    createdAt
    updatedAt
    archivedAt
    startedAt
    completedAt
    canceledAt
    snoozedUntilAt
    triagedAt
    state { id name type color }
    assignee { id name email }
    creator { id name email }
    team { id name key }
    project { id name }
    cycle { id number name }
    labels(first: 10) { nodes { id name color } }
    parent { id identifier title }
"""

PROJECTS_FIELDS = """
    id
    name
    description
    icon
    color
    slugId
    url
    progress
    health
    startDate
    targetDate
    createdAt
    updatedAt
    archivedAt
    completedAt
    canceledAt
    state
    lead { id name email }
    teams(first: 10) { nodes { id name } }
    members(first: 10) { nodes { id name } }
    status { id name type color }
"""

TEAMS_FIELDS = """
    id
    name
    description
    key
    icon
    color
    timezone
    private
    inviteHash
    createdAt
    updatedAt
    archivedAt
    members(first: 10) { nodes { id name email } }
"""

CYCLES_FIELDS = """
    id
    number
    name
    description
    progress
    startsAt
    endsAt
    completedAt
    createdAt
    updatedAt
    archivedAt
    scopeHistory
    completedIssueCountHistory
    completedScopeHistory
    issueCountHistory
    team { id name key }
"""

COMMENTS_FIELDS = """
    id
    body
    url
    createdAt
    updatedAt
    archivedAt
    editedAt
    issue { id identifier title }
    user { id name email }
    parent { id body }
"""

USERS_FIELDS = """
    id
    name
    displayName
    email
    avatarUrl
    active
    admin
    guest
    isMe
    timezone
    url
    createdAt
    updatedAt
    archivedAt
"""

LABELS_FIELDS = """
    id
    name
    description
    color
    createdAt
    updatedAt
    archivedAt
    team { id name key }
    creator { id name email }
    parent { id name }
    children(first: 10) { nodes { id name color } }
"""

TABLE_FIELDS = {
    "issues": ISSUES_FIELDS,
    "projects": PROJECTS_FIELDS,
    "teams": TEAMS_FIELDS,
    "cycles": CYCLES_FIELDS,
    "comments": COMMENTS_FIELDS,
    "users": USERS_FIELDS,
    "labels": LABELS_FIELDS,
}
