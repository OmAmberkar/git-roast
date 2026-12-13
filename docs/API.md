# API reference

The backend is a FastAPI app (`server/main.py`). All routes are under `/api`. Requests and responses are JSON.

Base URL in development: `http://127.0.0.1:8001`. In production the API and the frontend share one origin.

## Common behaviour

- **Rate limit:** 10 requests per IP per minute (`RATE_LIMIT_PER_MINUTE`), shared by `/api/roast` and
  `/api/scan-site`. Behind a proxy the IP is taken from `X-Forwarded-For`. Exceeding it returns `429 RATE_LIMITED`.
- **Cache:** a successful result is cached per target for `ROAST_CACHE_TTL` seconds (default 3600), up to 500 entries.
  Results that depended on a failed AI call are not cached.
- **Errors** are returned as `{"detail": "ERROR_CODE"}` with the matching HTTP status. Codes are listed below.
- **CORS:** only the origins in `ALLOWED_ORIGINS` may call the API from a browser. Allowed request headers are
  `Content-Type`, `X-Gemini-Key` and `X-Request-Id`.

### Request headers

| Header | Used by | Purpose |
| --- | --- | --- |
| `X-Request-Id` | both scan routes | 8 to 64 characters from `A-Za-z0-9-`. Lets the client poll progress for that request. Ignored if invalid. |
| `X-Gemini-Key` | `/api/roast` | Your own Gemini key (20 to 128 characters from `A-Za-z0-9_-`). Used for that request only, never logged or stored. |

## `GET /api/health`

Returns `{"status": "WAKING_UP", "system": "GIT_ROAST_CORE"}`. Use it to wake the server on a free plan.

## `POST /api/roast`

Scans a public GitHub repository.

```json
{ "repo_url": "https://github.com/owner/repo" }
```

`.git` suffixes and trailing slashes are accepted.

Without a Gemini key the response is built from the deterministic checks (`"source": "checks"`). With a key it also
contains an AI-written verdict (`"source": "ai+checks"`). If the key is rejected or the model fails, the checks
result is still returned with an `ai_error` field.

### Response

```json
{
  "kind": "repo",
  "roast": "SQL glued together from request data. One apostrophe and the database is theirs.",
  "score": 42,
  "fault_count": 5,
  "suggestions": ["Use prepared statements (PDO or mysqli with bound parameters)."],
  "standards": ["SQL built from variables or request data"],
  "findings": [
    {
      "id": "php_sqli",
      "severity": "high",
      "title": "SQL built from variables or request data",
      "evidence": "login.php:46 (+2 more)",
      "suggestion": "Use prepared statements (PDO or mysqli with bound parameters)."
    }
  ],
  "attacks": [
    {
      "id": "sqli",
      "name": "SQL injection",
      "icon": "database",
      "severity": "high",
      "how": "A quote character in the input rewrites your query. ...",
      "impact": "Database leak or wipe, and authentication bypass.",
      "owasp": "A03:2021 Injection",
      "cwe": "CWE-89",
      "via": ["php_sqli"]
    }
  ],
  "categories": [
    { "key": "secrets", "label": "Secrets and keys", "score": 0, "count": 0 },
    { "key": "code", "label": "Risky code", "score": 100, "count": 4 },
    { "key": "supply", "label": "Supply chain", "score": 0, "count": 0 },
    { "key": "hygiene", "label": "Hygiene", "score": 9, "count": 1 }
  ],
  "severity": { "high": 1, "medium": 3, "low": 1 },
  "source": "checks",
  "truncated": false,
  "files_scanned": 61,
  "files_total": 229
}
```

| Field | Meaning |
| --- | --- |
| `score` | 0 to 100 risk. Sum of finding points (high 15, medium 8, low 3), capped at 100. |
| `findings` | Every rule that fired, worst first. `evidence` cites a file and line, never a full secret. |
| `attacks` | The attacks those findings enable, worst first. `via` lists the finding ids behind each one. |
| `categories` | Risk per area, `score` 0 to 100 (area points × 3, capped). Used by the radar chart. |
| `severity` | Count of findings per severity. |
| `files_scanned` / `files_total` | Text files read versus text files found. When `files_scanned < files_total` the report is partial. |
| `truncated` | `true` when GitHub returned only part of the repository's file list. |
| `ai_error` | Present only if an AI verdict was requested and failed: `AI_KEY_REJECTED`, `AI_UNAVAILABLE` or `AI_BAD_RESPONSE`. |

## `POST /api/scan-site`

Runs a passive security check of a deployed site. The caller must confirm authorisation.

```json
{ "url": "https://example.com", "authorized": true }
```

`url` may omit the scheme (`https://` is assumed). `authorized` must be `true` or the request fails with
`400 AUTHORIZATION_REQUIRED`.

The response has the same shape as the repository response (`kind` is `"site"`), without `files_scanned`, and with:

```json
{
  "target": { "name": "example.com", "url": "https://example.com" },
  "meta": {
    "status": 200,
    "server": "cloudflare",
    "tls_version": "TLSv1.3",
    "tls_issuer": "SSL Corporation",
    "cert_days_left": 71,
    "response_ms": 3438
  }
}
```

Areas for a site report are `transport`, `browser`, `session` and `exposure`.

## `GET /api/progress/{request_id}`

Returns the live progress of a scan started with the same `X-Request-Id`:

```json
{ "percent": 55, "stage": "Testing cookies and CORS" }
```

An unknown or invalid id returns `{"percent": 0, "stage": "Starting"}`. Entries expire after 10 minutes.

Stages, repository scan: parsing URL (2%), reading metadata (5%), mapping the file tree (15%), reading sample files
(25% to 55%), running checks (60%), writing the verdict (70%, only with an AI key), done (100%).

Stages, site scan: validating target (5%), connecting (15%), reading headers (40%), cookies and CORS (55%), probing
exposed files (70%), building the report (90%), done (100%).

## Error codes

| Status | Code | Meaning |
| --- | --- | --- |
| 400 | `INVALID_GITHUB_URL` | Not a `github.com/owner/repo` URL |
| 400 | `INVALID_API_KEY_FORMAT` | The `X-Gemini-Key` value does not look like a key |
| 400 | `AUTHORIZATION_REQUIRED` | `authorized` was not `true` on `/api/scan-site` |
| 400 | `INVALID_SITE_URL` | Unparseable URL, bad scheme, credentials in the URL, or unsafe characters |
| 400 | `TARGET_NOT_PUBLIC` | The host is local, private, internal or otherwise not a public address |
| 400 | `PORT_NOT_ALLOWED` | Port other than 80, 443, 8080 or 8443 |
| 400 | `HOST_NOT_FOUND` | The domain does not resolve |
| 403 | `GITHUB_RATE_LIMIT_EXCEEDED` | GitHub refused the request. Set `GITHUB_TOKEN` |
| 404 | `REPO_NOT_FOUND_OR_PRIVATE` | The repository does not exist or is private |
| 429 | `RATE_LIMITED` | Too many requests from this IP |
| 500 | `INTERNAL_ERROR` | Unexpected server error |
| 502 | `GITHUB_UNREACHABLE`, `COULD_NOT_FETCH_GITHUB_CONTENT`, `COULD_NOT_READ_REPO_TREE` | GitHub could not be read |
| 502 | `CONNECTION_FAILED`, `TLS_HANDSHAKE_FAILED`, `REQUEST_FAILED`, `TOO_MANY_REDIRECTS` | The target site could not be scanned |

AI failures do not produce an error status. They appear as `ai_error` on an otherwise successful repository result.
