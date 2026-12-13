# What Git-Roast checks

Every finding comes from a rule in the code. Nothing is guessed by an AI. Each finding has an `id`, a severity
(`high` = 15 points, `medium` = 8, `low` = 3), the evidence, and a fix.

Findings are grouped into **areas** (the radar chart) and linked to the **attacks** they enable (the attack cards).
The mapping lives in `server/attacks.py`.

## Repository checks

Implemented in `server/checks.py`. The scanner reads the file tree (every path) and the text of up to **60** files,
each up to 150 KB, preferring secrets and manifests first, then source code, then everything else.

### Secrets and keys

| Id | Severity | What triggers it |
| --- | --- | --- |
| `secret` | high | AWS access key ID, GitHub token, Google API key, or a private key block in a scanned file |
| `secret` | medium | A hard-coded `api_key`, `secret`, `token` or `password` assignment with a 12+ character value (placeholders like `your_key`, `example`, `changeme` are ignored) |
| `committed_env` | high | A `.env` file is committed (`.env.example` and similar are fine) |
| `committed_keys` | high | Key files are committed: `.pem`, `.key`, `.p12`, `.pfx`, or `id_rsa`, `id_ed25519`, `id_ecdsa`, `id_dsa` |
| `fixture_keys` | low | The same key files when they live under `test`, `tests`, `spec`, `fixtures`, `testdata` or `examples` folders. Fine if they are throwaway certificates |

Secret values are redacted in the report (for example `AKIA****XY`). The full value is never shown or logged.

### Risky code

| Id | Severity | Languages | Pattern |
| --- | --- | --- | --- |
| `py_eval` | medium | Python | `eval(` or `exec(` |
| `py_shell_true` | high | Python | `subprocess` call with `shell=True` |
| `py_os_system` | medium | Python | `os.system(` |
| `yaml_unsafe` | medium | Python | `yaml.load(` without a safe loader |
| `py_pickle` | medium | Python | `pickle.load(` or `pickle.loads(` |
| `js_eval` | medium | JS, TS | `eval(` |
| `innerhtml` | medium | JS, TS, HTML | `.innerHTML =` |
| `react_dangerous_html` | low | JSX, TSX | `dangerouslySetInnerHTML` |
| `tls_verify_off` | high | Python, JS, TS | `verify=False` or `rejectUnauthorized: false` |
| `sql_format` | high | Python, JS, TS, PHP, Ruby, Java, C#, Go | SQL built with an f-string, `+`, `%` or `.format()` |
| `php_command_exec` | high | PHP | `system`, `exec`, `shell_exec`, `passthru`, `popen` or `proc_open` with a variable |
| `php_eval` | medium | PHP | `eval(` |
| `php_sqli` | high | PHP | A variable inside a double-quoted SQL string, SQL concatenated with a variable, or SQL on the same line as `$_GET`, `$_POST`, `$_REQUEST` or `$_COOKIE`. Prepared statements do not match |
| `php_xss` | medium | PHP | `echo` or `print` of request data |
| `php_include` | high | PHP | `include` or `require` of request data |
| `php_unserialize` | high | PHP | `unserialize` of request data |

Each rule produces **one finding** pointing at the first hit and counting the rest, for example
`login.php:46 (+2 more)`.

### Supply chain and hygiene

| Id | Severity | What triggers it |
| --- | --- | --- |
| `no_lockfile` | medium | A `package.json` exists but there is no lockfile |
| `deps_committed` | medium | `node_modules`, virtualenvs, caches or IDE folders are committed |
| `no_readme` | medium | No README |
| `no_license` | medium | No license file |
| `no_gitignore` | medium | No `.gitignore` |
| `no_tests` | medium | No test files or test folders |
| `large_file` | low | A committed file over 5 MB |
| `archived` | low | The repository is archived |
| `no_description` | low | The repository has no description |
| `todo_pile` | low | Five or more `TODO` or `FIXME` markers in scanned code |

## Live-site checks

Implemented in `server/webscan.py`. The scanner makes these requests, and no others:

1. `GET` of the URL you gave, following up to 4 redirects.
2. `GET http://<host>/` on port 80, only to see whether it redirects to HTTPS.
3. The same page again with an `Origin: https://git-roast-probe.example` header, to see how CORS responds.
4. `GET` of seven well-known paths: `/.env`, `/.git/HEAD`, `/.git/config`, `/phpinfo.php`, `/server-status`,
   `/.DS_Store` and `/.well-known/security.txt`.

A path only counts as exposed if the **content** matches (for example `.git/HEAD` must start with `ref:`). A catch-all
page that returns the home page for every URL is not a false positive. Exposed-file findings never include the
file's contents.

### Transport

| Id | Severity | What triggers it |
| --- | --- | --- |
| `no_https` | high | The site ends up on plain HTTP |
| `cert_invalid`, `cert_expired` | high | The TLS certificate is not trusted, or has expired |
| `cert_expiring` | medium or low | Medium at 14 days or fewer left, low at 30 days or fewer |
| `http_no_redirect` | medium | `http://` answers without redirecting to HTTPS |
| `no_hsts` | medium, or low if short | No `Strict-Transport-Security`, or `max-age` under 180 days |
| `mixed_content` | medium or low | An HTTPS page loads HTTP resources. Medium for scripts, frames and stylesheets, low for images |

Certificates are checked against the same CA bundle as the Python `requests` library (`certifi`).

### Browser defences

| Id | Severity | What triggers it |
| --- | --- | --- |
| `no_csp` | medium | No `Content-Security-Policy` |
| `weak_csp` | low | The policy allows `'unsafe-inline'`, `'unsafe-eval'` or `*` for scripts |
| `no_frame_protection` | medium | Neither `X-Frame-Options` nor CSP `frame-ancestors` |
| `no_xcto` | low | `X-Content-Type-Options: nosniff` is missing |
| `no_referrer_policy` | low | No `Referrer-Policy` |

### Sessions and CORS

| Id | Severity | What triggers it |
| --- | --- | --- |
| `cookie_no_secure` | medium for session-like names, else low | Cookies without `Secure` |
| `cookie_no_httponly` | medium for session-like names, else low | Cookies without `HttpOnly` |
| `cookie_no_samesite` | low | Cookies without `SameSite` |
| `cors_wildcard` | high, medium or low | High if an unknown origin is reflected **with** credentials, medium if reflected, low for a plain `*` |

A cookie name counts as session-like if it contains `sess`, `sid`, `auth`, `token`, `jwt` or `login`.

### Exposure

| Id | Severity | What triggers it |
| --- | --- | --- |
| `exposed_env` | high | `/.env` returns `KEY=value` lines |
| `exposed_git` | high | `/.git/HEAD` or `/.git/config` is readable |
| `exposed_misc` | medium or low | `phpinfo()` output or Apache `server-status` (medium), `.DS_Store` (low) |
| `server_banner` | low | `Server` header reveals a version number |
| `powered_by` | low | `X-Powered-By` is present |
| `no_security_txt` | low | `/.well-known/security.txt` is missing |

## Attacks

Findings are mapped to the attack they enable. Each attack card shows a plain explanation, the impact, a CWE id and
an OWASP Top 10 (2021) category.

| Attack | CWE | OWASP 2021 | Triggered by |
| --- | --- | --- | --- |
| Credential theft and account takeover | CWE-798 | A07 | `secret`, `committed_env`, `committed_keys`, `fixture_keys` |
| Remote code execution | CWE-95 | A03 | `py_eval`, `js_eval`, `php_eval` |
| Command injection | CWE-78 | A03 | `py_shell_true`, `py_os_system`, `php_command_exec` |
| SQL injection | CWE-89 | A03 | `sql_format`, `php_sqli` |
| Cross-site scripting | CWE-79 | A03 | `innerhtml`, `react_dangerous_html`, `php_xss` |
| File inclusion | CWE-98 | A03 | `php_include` |
| Insecure deserialization | CWE-502 | A08 | `yaml_unsafe`, `py_pickle`, `php_unserialize` |
| Man-in-the-middle interception | CWE-295 | A02 | `tls_verify_off` |
| Supply-chain poisoning | CWE-1104 | A06 | `no_lockfile`, `deps_committed` |
| Accidental file leaks | CWE-538 | A05 | `no_gitignore`, `large_file` |
| Silent regressions | CWE-1059 | A04 | `no_tests` |
| Eavesdropping on plaintext traffic | CWE-319 | A02 | `no_https` |
| SSL stripping and downgrade | CWE-319 | A02 | `http_no_redirect`, `no_hsts` |
| Broken or weak TLS | CWE-326 | A02 | `cert_invalid`, `cert_expired`, `cert_expiring` |
| Clickjacking | CWE-1021 | A05 | `no_frame_protection` |
| Script injection with no safety net | CWE-693 | A05 | `no_csp`, `weak_csp` |
| Session hijacking | CWE-614 | A07 | `cookie_no_secure`, `cookie_no_httponly` |
| Cross-site request forgery | CWE-352 | A01 | `cookie_no_samesite` |
| MIME sniffing attacks | CWE-430 | A05 | `no_xcto` |
| Reconnaissance from version banners | CWE-200 | A05 | `server_banner`, `powered_by` |
| Cross-origin data theft | CWE-942 | A05 | `cors_wildcard` |
| Sensitive file exposure | CWE-538 | A05 | `exposed_env`, `exposed_git`, `exposed_misc` |
| Mixed content tampering | CWE-311 | A02 | `mixed_content` |
| Referrer leakage | CWE-200 | A01 | `no_referrer_policy` |
| No way to report a bug | CWE-1059 | A09 | `no_security_txt` |

## Adding a rule

1. Add the rule to `CODE_RULES` in `server/checks.py` (or a check to `evaluate` in `server/webscan.py`).
2. Add a roast line to `QUIPS` (or `SITE_QUIPS`).
3. In `server/attacks.py`, map the finding id to an attack in `FINDING_ATTACK` and to an area in `FINDING_CATEGORY`.
   Add a new entry to `ATTACKS` if no existing attack fits.
4. Add a test to `server/test_checks.py` or `server/test_webscan.py`, including a safe sample that must **not** fire.
