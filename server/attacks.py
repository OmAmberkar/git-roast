"""
Turns findings into a security report: the attacks each finding enables,
risk per category, and severity counts. Shared by the repo checks and the
live-site scanner. Pure data and arithmetic: no network, no AI.
"""

SEVERITY_POINTS = {"high": 15, "medium": 8, "low": 3}
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

# attack id -> description shown in the report.
ATTACKS = {
    "credential_theft": {
        "name": "Credential theft and account takeover",
        "icon": "key",
        "how": "Bots scrape every public commit within minutes. Your secret is not hidden, it is published. "
               "They try it against AWS, GitHub, Stripe and your database before you finish your coffee.",
        "impact": "Cloud bills in the thousands, stolen data, and accounts that stop being yours.",
        "owasp": "A07:2021 Identification and Authentication Failures",
        "cwe": "CWE-798",
    },
    "rce": {
        "name": "Remote code execution",
        "icon": "terminal",
        "how": "User-controlled text reaches eval or exec. The attacker does not hack you, they type their "
               "program into your input box and your server runs it.",
        "impact": "Full server takeover, data theft, and a new crypto miner on your bill.",
        "owasp": "A03:2021 Injection",
        "cwe": "CWE-95",
    },
    "command_injection": {
        "name": "Command injection",
        "icon": "terminal",
        "how": "Input is glued into a shell command. One semicolon and the shell runs whatever the attacker "
               "appends, with your server's permissions.",
        "impact": "Arbitrary commands on the host, file theft, and lateral movement.",
        "owasp": "A03:2021 Injection",
        "cwe": "CWE-78",
    },
    "sqli": {
        "name": "SQL injection",
        "icon": "database",
        "how": "A quote character in the input rewrites your query. Dump the users table, delete it, or log "
               "in as admin without knowing a password.",
        "impact": "Database leak or wipe, and authentication bypass.",
        "owasp": "A03:2021 Injection",
        "cwe": "CWE-89",
    },
    "xss": {
        "name": "Cross-site scripting (XSS)",
        "icon": "code",
        "how": "Attacker script runs in your user's browser with your user's session. Cookies stolen, buttons "
               "clicked, pages rewritten, and all of it signed with your domain name.",
        "impact": "Session theft, account takeover, and defaced pages.",
        "owasp": "A03:2021 Injection",
        "cwe": "CWE-79",
    },
    "deserialization": {
        "name": "Insecure deserialization",
        "icon": "bug",
        "how": "Your code loads a crafted pickle or YAML file and executes the attacker's payload while it "
               "is simply trying to read the data.",
        "impact": "Remote code execution through a file that looked like data.",
        "owasp": "A08:2021 Software and Data Integrity Failures",
        "cwe": "CWE-502",
    },
    "mitm": {
        "name": "Man-in-the-middle interception",
        "icon": "eye",
        "how": "With certificate checks off, anyone on the network path can read and rewrite your traffic "
               "and your code will happily thank them for it.",
        "impact": "Intercepted credentials and tampered responses.",
        "owasp": "A02:2021 Cryptographic Failures",
        "cwe": "CWE-295",
    },
    "supply_chain": {
        "name": "Supply-chain poisoning",
        "icon": "link",
        "how": "Without pinned dependencies every install pulls whatever exists today. One poisoned release "
               "upstream and it ships straight to your users.",
        "impact": "Malicious code inside your own build.",
        "owasp": "A06:2021 Vulnerable and Outdated Components",
        "cwe": "CWE-1104",
    },
    "file_inclusion": {
        "name": "File inclusion",
        "icon": "folder-open",
        "how": "The page includes a file named by the visitor. Point it at /etc/passwd to read it, or at a "
               "remote script and your server runs it as its own.",
        "impact": "Local file disclosure and remote code execution.",
        "owasp": "A03:2021 Injection",
        "cwe": "CWE-98",
    },
    "leaked_artifacts": {
        "name": "Accidental file leaks",
        "icon": "file",
        "how": "Local files, build output and caches get committed because nothing told git to ignore them. "
               "Public history never forgets them.",
        "impact": "Internal paths, configs and tokens exposed to anyone with a clone.",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-538",
    },
    "unreviewed_change": {
        "name": "Silent regressions",
        "icon": "clock",
        "how": "No tests means the next change breaks something quietly, and a security fix can be reverted "
               "without anyone noticing.",
        "impact": "Old vulnerabilities coming back unannounced.",
        "owasp": "A04:2021 Insecure Design",
        "cwe": "CWE-1059",
    },
    # ----- Live site attacks -----
    "plaintext_traffic": {
        "name": "Eavesdropping on plaintext traffic",
        "icon": "lock-open",
        "how": "The site answers over plain HTTP. Anyone on the same Wi-Fi reads logins, cookies and form "
               "data like a newspaper.",
        "impact": "Credentials and sessions stolen in transit.",
        "owasp": "A02:2021 Cryptographic Failures",
        "cwe": "CWE-319",
    },
    "ssl_strip": {
        "name": "SSL stripping and downgrade",
        "icon": "lock-open",
        "how": "Nothing forces browsers to stay on HTTPS. On public Wi-Fi the attacker keeps the victim on "
               "HTTP, reads the login, and passes it along so nobody notices.",
        "impact": "Silent interception even though you bought a certificate.",
        "owasp": "A02:2021 Cryptographic Failures",
        "cwe": "CWE-319",
    },
    "cert_failure": {
        "name": "Broken or weak TLS",
        "icon": "shield-off",
        "how": "An invalid, expired or outdated TLS setup trains users to click through warnings, and the "
               "next attacker's warning looks identical.",
        "impact": "Browser warnings, lost trust, and an easier interception.",
        "owasp": "A02:2021 Cryptographic Failures",
        "cwe": "CWE-326",
    },
    "clickjacking": {
        "name": "Clickjacking",
        "icon": "layers",
        "how": "Your page loads inside an invisible frame on the attacker's site. The victim thinks they click "
               "a harmless button and they actually click yours.",
        "impact": "Unwanted purchases, settings changes and approvals.",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-1021",
    },
    "xss_no_csp": {
        "name": "Script injection with no safety net",
        "icon": "code",
        "how": "There is no Content-Security-Policy, so any script an attacker manages to inject runs without "
               "limits. CSP is the seatbelt and you took it off.",
        "impact": "XSS becomes full session theft instead of a contained bug.",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-693",
    },
    "session_hijack": {
        "name": "Session hijacking",
        "icon": "cookie",
        "how": "Cookies without Secure or HttpOnly can be read by scripts or sent over plain HTTP. One XSS bug "
               "or one coffee-shop network and the session walks out the door.",
        "impact": "Attacker logs in as your user without a password.",
        "owasp": "A07:2021 Identification and Authentication Failures",
        "cwe": "CWE-614",
    },
    "csrf": {
        "name": "Cross-site request forgery",
        "icon": "swap",
        "how": "Cookies without SameSite get sent with requests started from other sites. An attacker's page "
               "can make your logged-in user transfer, delete or change things without knowing.",
        "impact": "Actions performed as the victim.",
        "owasp": "A01:2021 Broken Access Control",
        "cwe": "CWE-352",
    },
    "mime_sniff": {
        "name": "MIME sniffing attacks",
        "icon": "file",
        "how": "Without X-Content-Type-Options, browsers guess file types. An uploaded 'image' that is really "
               "a script can get executed.",
        "impact": "Script execution from files that should never run.",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-430",
    },
    "info_disclosure": {
        "name": "Reconnaissance from version banners",
        "icon": "eye",
        "how": "Headers announce your exact server and framework version. Attackers read them and fire the "
               "matching public exploit instead of guessing.",
        "impact": "Faster, more accurate targeted attacks.",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-200",
    },
    "cors_abuse": {
        "name": "Cross-origin data theft",
        "icon": "swap",
        "how": "CORS lets any website read responses meant for your users. A malicious page quietly fetches "
               "their private data with their own cookies.",
        "impact": "Private data readable from any origin.",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-942",
    },
    "exposed_files": {
        "name": "Sensitive file exposure",
        "icon": "folder-open",
        "how": "Files that should never be public are served to anyone who asks. Scanners request these exact "
               "paths on every site, all day, for free.",
        "impact": "Source code, secrets and configuration downloaded without any hacking.",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-538",
    },
    "mixed_content": {
        "name": "Mixed content tampering",
        "icon": "layers",
        "how": "An HTTPS page pulls resources over plain HTTP. Anyone on the path can swap that script for "
               "their own and your padlock stays green.",
        "impact": "Injected code on an apparently secure page.",
        "owasp": "A02:2021 Cryptographic Failures",
        "cwe": "CWE-311",
    },
    "referrer_leak": {
        "name": "Referrer leakage",
        "icon": "eye",
        "how": "Full URLs, including tokens and private paths, are sent to every third-party site you link or "
               "load from.",
        "impact": "Internal URLs and tokens leaked to other sites.",
        "owasp": "A01:2021 Broken Access Control",
        "cwe": "CWE-200",
    },
    "disclosure_gap": {
        "name": "No way to report a bug",
        "icon": "mail",
        "how": "There is no security.txt, so a researcher who finds your bug has nowhere to send it. They post "
               "it publicly or sell it, and you learn from social media.",
        "impact": "Vulnerabilities disclosed the loud way.",
        "owasp": "A09:2021 Security Logging and Monitoring Failures",
        "cwe": "CWE-1059",
    },
}

# finding id -> attack id
FINDING_ATTACK = {
    # repo
    "secret": "credential_theft", "committed_env": "credential_theft", "committed_keys": "credential_theft",
    "fixture_keys": "credential_theft",
    "py_eval": "rce", "js_eval": "rce",
    "py_shell_true": "command_injection", "py_os_system": "command_injection",
    "sql_format": "sqli",
    "innerhtml": "xss", "react_dangerous_html": "xss",
    "yaml_unsafe": "deserialization", "py_pickle": "deserialization",
    "tls_verify_off": "mitm",
    "php_command_exec": "command_injection", "php_eval": "rce", "php_sqli": "sqli", "php_xss": "xss",
    "php_include": "file_inclusion", "php_unserialize": "deserialization",
    "no_lockfile": "supply_chain", "deps_committed": "supply_chain",
    "no_gitignore": "leaked_artifacts", "large_file": "leaked_artifacts",
    "no_tests": "unreviewed_change",
    # site
    "no_https": "plaintext_traffic", "http_no_redirect": "ssl_strip", "no_hsts": "ssl_strip",
    "cert_invalid": "cert_failure", "cert_expired": "cert_failure", "cert_expiring": "cert_failure",
    "tls_old": "cert_failure",
    "no_frame_protection": "clickjacking",
    "no_csp": "xss_no_csp", "weak_csp": "xss_no_csp",
    "cookie_no_secure": "session_hijack", "cookie_no_httponly": "session_hijack",
    "cookie_no_samesite": "csrf",
    "no_xcto": "mime_sniff",
    "server_banner": "info_disclosure", "powered_by": "info_disclosure",
    "cors_wildcard": "cors_abuse",
    "exposed_env": "exposed_files", "exposed_git": "exposed_files", "exposed_misc": "exposed_files",
    "mixed_content": "mixed_content",
    "no_referrer_policy": "referrer_leak",
    "no_security_txt": "disclosure_gap",
}

CATEGORY_LABELS = {
    "secrets": "Secrets and keys",
    "code": "Risky code",
    "supply": "Supply chain",
    "hygiene": "Hygiene",
    "transport": "Transport security",
    "browser": "Browser defences",
    "session": "Sessions and CORS",
    "exposure": "Exposure",
}

REPO_CATEGORIES = ["secrets", "code", "supply", "hygiene"]
SITE_CATEGORIES = ["transport", "browser", "session", "exposure"]

FINDING_CATEGORY = {
    "secret": "secrets", "committed_env": "secrets", "committed_keys": "secrets", "fixture_keys": "secrets",
    "py_eval": "code", "js_eval": "code", "py_shell_true": "code", "py_os_system": "code", "sql_format": "code",
    "innerhtml": "code", "react_dangerous_html": "code", "yaml_unsafe": "code", "py_pickle": "code",
    "tls_verify_off": "code",
    "php_command_exec": "code", "php_eval": "code", "php_sqli": "code", "php_xss": "code",
    "php_include": "code", "php_unserialize": "code",
    "no_lockfile": "supply", "deps_committed": "supply",
    "no_https": "transport", "http_no_redirect": "transport", "no_hsts": "transport", "cert_invalid": "transport",
    "cert_expired": "transport", "cert_expiring": "transport", "tls_old": "transport", "mixed_content": "transport",
    "no_frame_protection": "browser", "no_csp": "browser", "weak_csp": "browser", "no_xcto": "browser",
    "no_referrer_policy": "browser",
    "cookie_no_secure": "session", "cookie_no_httponly": "session", "cookie_no_samesite": "session",
    "cors_wildcard": "session",
    "exposed_env": "exposure", "exposed_git": "exposure", "exposed_misc": "exposure", "server_banner": "exposure",
    "powered_by": "exposure", "no_security_txt": "exposure",
}


def analyze(findings: list[dict], kind: str) -> dict:
    """Return attacks, category risk and severity counts for a list of findings."""
    categories = REPO_CATEGORIES if kind == "repo" else SITE_CATEGORIES
    default_category = "hygiene" if kind == "repo" else "exposure"

    points = {c: 0 for c in categories}
    counts = {c: 0 for c in categories}
    severity = {"high": 0, "medium": 0, "low": 0}
    grouped: dict[str, list[dict]] = {}

    for f in findings:
        severity[f["severity"]] = severity.get(f["severity"], 0) + 1
        cat = FINDING_CATEGORY.get(f["id"], default_category)
        if cat not in points:
            cat = default_category
        points[cat] += SEVERITY_POINTS.get(f["severity"], 0)
        counts[cat] += 1
        attack_id = FINDING_ATTACK.get(f["id"])
        if attack_id:
            grouped.setdefault(attack_id, []).append(f)

    attacks = []
    for attack_id, items in grouped.items():
        info = ATTACKS[attack_id]
        worst = min(items, key=lambda f: SEVERITY_ORDER[f["severity"]])["severity"]
        attacks.append({
            "id": attack_id,
            "name": info["name"],
            "icon": info["icon"],
            "severity": worst,
            "how": info["how"],
            "impact": info["impact"],
            "owasp": info["owasp"],
            "cwe": info["cwe"],
            "via": [f["id"] for f in items],
        })
    attacks.sort(key=lambda a: (SEVERITY_ORDER[a["severity"]], -len(a["via"]), a["name"]))

    return {
        "attacks": attacks,
        "categories": [
            {"key": c, "label": CATEGORY_LABELS[c], "score": min(100, points[c] * 3), "count": counts[c]}
            for c in categories
        ],
        "severity": severity,
    }
