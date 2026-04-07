# Linear API Documentation

## Authorization

Linear supports two authentication methods. The preferred method for a data connector is **Personal API Key** authentication, as it does not require an interactive OAuth flow.

### Preferred Method: Personal API Key

Generate a personal API key from Linear workspace **Settings > Security & access > Personal API keys**.

Pass the key in the `Authorization` header without a `Bearer` prefix:

```
Authorization: <YOUR_API_KEY>
```

Example request:

```bash
curl -X POST https://api.linear.app/graphql \
  -H "Content-Type: application/json" \
  -H "Authorization: lin_api_xxxxxxxxxxxx" \
  -d '{"query": "{ viewer { id name email } }"}'
```

### Alternative Method: OAuth 2.0

For multi-user applications, OAuth 2.0 is recommended. The connector stores `client_id`, `client_secret`, and `refresh_token`, then exchanges for a short-lived access token (24-hour validity) at runtime. The connector does **not** run user-facing OAuth flows.

| OAuth Endpoint | URL |
|---|---|
| Authorization | `https://linear.app/oauth/authorize` |
| Token Exchange | `POST https://api.linear.app/oauth/token` |
| Token Revocation | `POST https://api.linear.app/oauth/revoke` |

**Available scopes:**
- `read` — Read-only access (sufficient for a data connector)
- `write` — Modification capabilities
- `admin` — Unrestricted administrative access

**Refresh token request (URL-encoded form body):**

```
POST https://api.linear.app/oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&client_id=<CLIENT_ID>&client_secret=<CLIENT_SECRET>
```

A 30-minute grace period applies during token refresh to handle transient network failures.

---

## Object List

The Linear GraphQL API exposes a static set of queryable top-level objects. The object list is static (not dynamically retrievable via a metadata API). All reads use `POST https://api.linear.app/graphql`.

**Objects in scope for this connector:**

| Object | Top-Level Query Field | Description |
|---|---|---|
| issues | `issues` | Tasks and bugs tracked in Linear |
| projects | `projects` | Groupings of related issues toward a goal |
| teams | `teams` | Organizational teams within a workspace |
| cycles | `cycles` | Time-boxed sprints (per team) |
| comments | `comments` | Comments on issues |
| users | `users` | Workspace members |
| labels | `issueLabels` | Labels for categorizing issues |

**Additional objects available (not in scope for this batch):**
- `workflowStates` — Issue status definitions per team
- `attachments` — Files attached to issues
- `issueRelations` — Links between issues (blocks, duplicates, etc.)
- `projectMilestones` — Milestones within projects
- `initiatives` — High-level groupings above projects

**Example: list all teams (to discover workspace structure)**

```graphql
query {
  teams {
    nodes {
      id
      name
      key
    }
  }
}
```

---

## Object Schema

All schema introspection is available via the GraphQL endpoint itself using the standard `__schema` introspection query. The types below are derived from the official Linear SDK schema and Apollo Studio reference.

### issues

```graphql
query {
  issues(first: 50) {
    nodes {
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
      state {
        id
        name
        type
        color
      }
      assignee {
        id
        name
        email
      }
      creator {
        id
        name
        email
      }
      team {
        id
        name
        key
      }
      project {
        id
        name
      }
      cycle {
        id
        number
        name
      }
      labels {
        nodes {
          id
          name
          color
        }
      }
      parent {
        id
        identifier
        title
      }
    }
  }
}
```

### projects

```graphql
query {
  projects(first: 50) {
    nodes {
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
      lead {
        id
        name
        email
      }
      teams {
        nodes {
          id
          name
        }
      }
      members {
        nodes {
          id
          name
        }
      }
      status {
        id
        name
        type
        color
      }
    }
  }
}
```

### teams

```graphql
query {
  teams(first: 50) {
    nodes {
      id
      name
      description
      key
      icon
      color
      timezone
      private
      inviteHash
      url
      createdAt
      updatedAt
      archivedAt
      members {
        nodes {
          id
          name
          email
        }
      }
    }
  }
}
```

### cycles

```graphql
query {
  cycles(first: 50) {
    nodes {
      id
      number
      name
      description
      url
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
      team {
        id
        name
        key
      }
    }
  }
}
```

### comments

```graphql
query {
  comments(first: 50) {
    nodes {
      id
      body
      url
      createdAt
      updatedAt
      archivedAt
      editedAt
      issue {
        id
        identifier
        title
      }
      user {
        id
        name
        email
      }
      parent {
        id
        body
      }
    }
  }
}
```

### users

```graphql
query {
  users(first: 50) {
    nodes {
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
    }
  }
}
```

### labels (issueLabels)

```graphql
query {
  issueLabels(first: 50) {
    nodes {
      id
      name
      description
      color
      createdAt
      updatedAt
      archivedAt
      team {
        id
        name
        key
      }
      creator {
        id
        name
        email
      }
      parent {
        id
        name
      }
      children {
        nodes {
          id
          name
          color
        }
      }
    }
  }
}
```

---

## Get Object Primary Keys

All Linear objects use a UUID `id` field as the primary key. Primary keys are static and do not require API discovery.

| Object | Primary Key | Type | Notes |
|---|---|---|---|
| issues | `id` | UUID (String) | Human-readable alias: `identifier` (e.g., `ENG-123`) |
| projects | `id` | UUID (String) | Also has `slugId` (short URL-safe string) |
| teams | `id` | UUID (String) | Also has `key` (short team prefix, e.g., `ENG`) |
| cycles | `id` | UUID (String) | Also has `number` (sequential integer per team) |
| comments | `id` | UUID (String) | |
| users | `id` | UUID (String) | |
| labels | `id` | UUID (String) | |

Example: fetch a single issue by primary key

```graphql
query {
  issue(id: "a1b2c3d4-e5f6-7890-abcd-ef1234567890") {
    id
    identifier
    title
    state {
      id
      name
    }
  }
}
```

---

## Object Ingestion Type

| Object | Ingestion Type | Cursor Field | Notes |
|---|---|---|---|
| issues | `cdc` | `updatedAt` | `updatedAt` changes on any edit; supports filter `{ updatedAt: { gt: "..." } }` |
| projects | `cdc` | `updatedAt` | Same pattern as issues |
| teams | `cdc` | `updatedAt` | Teams change infrequently; full refresh acceptable |
| cycles | `cdc` | `updatedAt` | Scoped to teams; `completedAt` indicates terminal state |
| comments | `cdc` | `updatedAt` | No soft-delete; deleted comments are not returned |
| users | `cdc` | `updatedAt` | Active/inactive controlled by `active` field |
| labels | `cdc` | `updatedAt` | Nested parent/child labels |

**Delete Handling:** Linear does not expose a deleted-records API endpoint. Objects that are archived are soft-deleted and include an `archivedAt` timestamp. Truly deleted objects are not returned in responses. The ingestion type is therefore `cdc` (upserts only), not `cdc_with_deletes`. Connectors should treat missing records as a signal to check archival state using the `includeArchived: true` pagination flag.

---

## Read API for Data Retrieval

### Endpoint

```
POST https://api.linear.app/graphql
Content-Type: application/json
Authorization: <API_KEY>
```

All requests are HTTP `POST` with a JSON body containing a `query` string and optional `variables` map.

### Pagination

Linear implements **Relay-style cursor-based pagination**. Every list field returns a `Connection` type with `nodes`, `edges`, and `pageInfo`.

**Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `first` | Int | Number of records to return (max 250, default 50) |
| `after` | String | Cursor from `pageInfo.endCursor` for forward pagination |
| `last` | Int | For reverse pagination (rarely needed for sync) |
| `before` | String | Cursor for reverse pagination |
| `orderBy` | PaginationOrderBy | `createdAt` (default) or `updatedAt` |
| `includeArchived` | Boolean | Include archived/soft-deleted records (default false) |

**Response shape:**

```json
{
  "data": {
    "issues": {
      "nodes": [...],
      "pageInfo": {
        "hasNextPage": true,
        "endCursor": "YXJyYXljb25uZWN0aW9uLjI1",
        "hasPreviousPage": false,
        "startCursor": "YXJyYXljb25uZWN0aW9uLjA="
      }
    }
  }
}
```

**Pagination loop (Python pseudocode):**

```python
import requests

ENDPOINT = "https://api.linear.app/graphql"
HEADERS = {"Authorization": api_key, "Content-Type": "application/json"}

query = """
query Issues($first: Int, $after: String, $orderBy: PaginationOrderBy) {
  issues(first: $first, after: $after, orderBy: $orderBy) {
    nodes {
      id
      identifier
      title
      updatedAt
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""

cursor = None
has_next = True
while has_next:
    variables = {"first": 100, "after": cursor, "orderBy": "updatedAt"}
    response = requests.post(ENDPOINT, json={"query": query, "variables": variables}, headers=HEADERS)
    data = response.json()["data"]["issues"]
    yield data["nodes"]
    has_next = data["pageInfo"]["hasNextPage"]
    cursor = data["pageInfo"]["endCursor"]
```

### Incremental Sync (CDC Pattern)

Linear supports incremental reads by combining `orderBy: updatedAt` with a `filter` on `updatedAt`. This is the recommended pattern for periodic sync.

**Example: fetch issues updated after a checkpoint**

```graphql
query IncrementalIssues($after: String, $updatedAfter: DateTimeFilter) {
  issues(
    first: 100
    after: $after
    orderBy: updatedAt
    filter: { updatedAt: { gt: $updatedAfter } }
  ) {
    nodes {
      id
      identifier
      title
      updatedAt
      archivedAt
      state { id name }
      assignee { id name }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
```

Variables:

```json
{
  "updatedAfter": "2024-01-01T00:00:00.000Z"
}
```

After each sync, store the maximum `updatedAt` value seen and use it as `updatedAfter` for the next run. Apply a **lookback window** of 30 minutes to guard against clock skew and late-arriving updates.

**Archived records:** To detect soft-deleted (archived) records, pass `includeArchived: true` and check whether `archivedAt` is non-null:

```graphql
issues(first: 100, orderBy: updatedAt, includeArchived: true, filter: { updatedAt: { gt: "..." } }) {
  nodes {
    id
    archivedAt
    updatedAt
  }
}
```

### Filtering Options

Linear supports filtering on any paginated connection via the `filter` argument. Filters can be composed with `and`/`or` logic.

**Comparators available for each field type:**

| Type | Comparators |
|---|---|
| String | `eq`, `neq`, `in`, `nin`, `eqIgnoreCase`, `neqIgnoreCase`, `startsWith`, `endsWith`, `contains`, `notContains`, `null` |
| Numeric / Float | `eq`, `neq`, `in`, `nin`, `lt`, `lte`, `gt`, `gte`, `null` |
| DateTime | `eq`, `neq`, `lt`, `lte`, `gt`, `gte`, `null` (also accepts ISO 8601 durations e.g. `P2W`) |
| Boolean | `eq`, `neq` |

**Filter examples:**

```graphql
# Issues assigned to a specific user
issues(filter: { assignee: { email: { eq: "user@example.com" } } })

# High-priority issues (priority 1 = Urgent, 2 = High)
issues(filter: { priority: { lte: 2 } })

# Issues updated in the last 2 weeks (relative date)
issues(filter: { updatedAt: { gt: "-P2W" } })

# Issues with a specific label
issues(filter: { labels: { name: { eq: "Bug" } } })

# Logical OR: issues in state "In Progress" OR "In Review"
issues(filter: { or: [
  { state: { name: { eq: "In Progress" } } },
  { state: { name: { eq: "In Review" } } }
]})
```

### Sorting Options

Sorting is controlled by the `orderBy` parameter on pagination arguments:

| Value | Description |
|---|---|
| `createdAt` | Sort by creation time (default) |
| `updatedAt` | Sort by last update time (recommended for incremental sync) |

Direction is always descending (most recent first) when using `updatedAt`.

### Deleted / Trashed Records

- `trashed: true` on an issue means it is in the trash bin (not yet permanently deleted).
- `archivedAt` is non-null for soft-archived objects.
- Permanently deleted objects are not returned even with `includeArchived: true`.

### Rate Limits

Linear uses the **leaky bucket algorithm** (tokens refill at a constant rate).

**Request limits (authenticated with API key):**

| Limit Type | Limit | Scope | Period |
|---|---|---|---|
| Requests | 5,000 | Per user | 1 hour |
| Complexity points | 3,000,000 | Per user | 1 hour |
| Max single query complexity | 10,000 | Per request | — |

**Complexity calculation:**
- Each scalar field = 0.1 points
- Each object field = 1 point
- Connections multiply by the `first` pagination argument (default 50)

To minimize complexity, limit `first` to 50–100 and avoid deeply nested sub-queries in a single request.

**Rate limit response headers:**

| Header | Description |
|---|---|
| `X-RateLimit-Requests-Limit` | Max requests per window |
| `X-RateLimit-Requests-Remaining` | Remaining requests |
| `X-RateLimit-Requests-Reset` | Unix timestamp for reset |
| `X-Complexity` | Complexity of the current request |
| `X-RateLimit-Complexity-Limit` | Max complexity per window |
| `X-RateLimit-Complexity-Remaining` | Remaining complexity budget |

**Error response when rate limited:**

HTTP 400 with body:

```json
{
  "errors": [
    {
      "extensions": {
        "code": "RATELIMITED"
      }
    }
  ]
}
```

**Recommended handling:** Inspect `X-RateLimit-Requests-Remaining` after each response. If it drops below a threshold (e.g., 100), pause and wait for the reset timestamp. On `RATELIMITED` errors, implement exponential backoff starting at 1 second.

---

## Field Type Mapping

Linear GraphQL scalars map to standard types as follows:

| Linear / GraphQL Type | Standard Type | Notes |
|---|---|---|
| `ID` | String | UUID format |
| `String` | String | UTF-8 text |
| `Float` | Float / Double | Used for `number` (issue number) and `estimate` |
| `Int` | Integer | Used for `priority` |
| `Boolean` | Boolean | |
| `DateTime` | Timestamp / String | ISO 8601 with timezone (e.g., `2024-01-15T10:30:00.000Z`) |
| `TimelessDate` | Date / String | ISO 8601 date without time (e.g., `2024-03-01`) — used for `dueDate`, `startDate`, `targetDate` |
| `JSONObject` | JSON / String | Arbitrary JSON blob |
| Enum (e.g., `ProjectUpdateHealthType`) | String | Enum values are strings |
| Connection types | Array | Flatten `nodes` into rows |

**Special field behaviors:**

- **`priority` (Issue):** Integer enum — `0` = No Priority, `1` = Urgent, `2` = High, `3` = Medium, `4` = Low. Higher numeric value = lower priority.
- **`priorityLabel` (Issue):** Human-readable string version of `priority` (e.g., `"High"`).
- **`identifier` (Issue):** Team key + number, e.g., `ENG-42`. Human-readable ID used in the UI.
- **`number` (Issue, Cycle):** Float type in the GraphQL schema but semantically an integer (no decimal component in practice).
- **`archivedAt`:** Non-null means the object is soft-deleted.
- **`trashed` (Issue):** `true` if in the trash bin; the issue may be permanently deleted later.
- **`progress` (Project, Cycle):** Float from `0.0` to `1.0` representing completion percentage.
- **`scopeHistory`, `completedIssueCountHistory`, `completedScopeHistory`, `issueCountHistory` (Cycle):** Arrays of floats tracking daily snapshots of cycle metrics.
- **`health` (Project):** Enum string — `onTrack`, `atRisk`, `offTrack`.
- **`state` (Project):** String enum — `planned`, `started`, `paused`, `completed`, `canceled`.
- **`active` (User):** Boolean — `false` for deactivated or suspended workspace members.
- **`admin` (User):** Boolean — `true` for workspace administrators.
- **`guest` (User):** Boolean — `true` for guest accounts with limited workspace access.

---

## Sources and References

### Research Log

| Source Type | URL | Accessed (UTC) | Confidence | What it confirmed |
|---|---|---|---|---|
| Official Docs | https://linear.app/developers/graphql | 2026-04-04 | High | Base URL, auth methods, query examples for issues/teams |
| Official Docs | https://linear.app/developers/pagination | 2026-04-04 | High | Relay cursor pagination, `first`/`after`/`orderBy`, `includeArchived`, `pageInfo` structure |
| Official Docs | https://linear.app/developers/rate-limiting | 2026-04-04 | High | Rate limits (5,000 req/hr, 3M complexity/hr), leaky bucket, response headers, error codes |
| Official Docs | https://linear.app/developers/filtering | 2026-04-04 | High | Filter comparators, logical operators, relationship filtering, relative date support |
| Official Docs | https://linear.app/developers/oauth-2-0-authentication | 2026-04-04 | High | OAuth endpoints, scopes, token lifecycle, refresh flow, PKCE |
| Official Schema | https://github.com/linear/linear/blob/master/packages/sdk/src/schema.graphql | 2026-04-04 | High | Type system, connection patterns, `PageInfo`, scalar types |
| Official Schema | https://github.com/linear/linear/blob/master/packages/sdk/src/_generated_documents.graphql | 2026-04-04 | High | Fragment field listings for Issue, Project, Cycle, Comment, User |
| Airbyte | https://docs.airbyte.com/integrations/sources/linear | 2026-04-04 | Medium | Supported streams list (19 streams), sync modes (full refresh only), leaky bucket rate limiting note |
| Airbyte OSS | https://github.com/linear/linear-airbyte-source | 2026-04-04 | Medium | 26 streams confirmed, GraphQL API usage, auth via integration API token |
| Webhook Guide | https://inventivehq.com/blog/linear-webhooks-guide | 2026-04-04 | Medium | Issue/Project/Cycle/Comment/User field payloads with types, priority encoding |
| Go SDK Docs | https://pkg.go.dev/github.com/guillermo/linear/linear-api | 2026-04-04 | Medium | Type definitions for all 7 object types, connection patterns, helper function signatures |
| dltHub | https://dlthub.com/context/source/linear | 2026-04-04 | Medium | Confirmed API key auth, base URL, rate limit 429 handling |
| Rollout Guide | https://rollout.com/integration-guides/linear/api-essentials | 2026-04-04 | Low | Rate limits (cross-referenced with official docs — values differ; official docs used) |
| Medium Article | https://medium.com/hacksnextdoor/building-my-first-cli-on-top-of-linear-using-graphql-619d5be7deab | 2026-04-04 | Low | `viewer` query, `teams`, `organization` root fields, `previousIdentifiers` field |

### Conflict Notes

- **Rate limit numbers:** The Rollout guide cited different limits (1,500 req/hr for API keys, 250,000 complexity/hr) compared to the official rate limiting page (5,000 req/hr, 3,000,000 complexity/hr). The **official Linear developers documentation was used** as authoritative.
- **Airbyte sync modes:** Airbyte's connector supports full refresh only; this does not reflect a limitation of the Linear API itself. The API supports incremental reads via `filter` + `orderBy: updatedAt` as confirmed by official docs.
- **`issueLabels` vs `labels`:** The top-level query field is `issueLabels` (not `labels`). Labels can also be accessed via `organization { labels { ... } }` or nested under team. The `issueLabels` top-level field is the standard approach for listing all workspace labels.

### Implementation Notes

1. **No native incremental delete sync:** Linear does not provide a stream of deleted records. Implement reconciliation by checking `archivedAt` and `trashed` fields, or use webhooks for real-time delete detection (out of scope for batch connector).
2. **Complexity budget management:** When requesting deeply nested fields (e.g., issues with embedded labels, state, assignee, and project), a single page of 100 issues with full nesting can approach the 10,000 per-query complexity limit. Reduce `first` to 50 or flatten queries when hitting complexity errors.
3. **Cycles are team-scoped:** There is no global `cycles` top-level query. To fetch all cycles, either query `cycles` per team (`team { cycles { ... } }`) or use the global `cycles` connection (if available in current schema). Cross-reference via team membership.
4. **Labels hierarchy:** Labels support parent/child relationships. The `parent` field on `IssueLabel` is nullable; top-level labels have no parent.
5. **Users include bots:** The `users` query may return integration users and bot accounts. Filter on `guest: false` or `active: true` for human workspace members.
