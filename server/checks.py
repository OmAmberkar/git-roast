"""
Deterministic checks. No AI and no API key needed.

Every finding comes from a rule and cites a file and line, so the roast and
the security report can be trusted. Secret values are never shown in full.
"""
import re
from pathlib import PurePosixPath

from attacks import analyze, SEVERITY_POINTS

# Quip used in the roast for each finding id. Falls back to the title.
QUIPS = {
    "committed_env": "You committed a .env file, so your secrets now belong to the internet.",
    "committed_keys": "Private key files in the repo. Bold of you to publish them.",
    "secret": "Hard-coded secrets sitting in plain sight. Security has been notified and is laughing.",
    "no_readme": "No README. The only documentation is a commit message that says 'fix'.",
    "no_license": "No license file. Nobody is legally allowed to be impressed.",
    "no_tests": "Zero tests. Your confidence is the only thing being tested.",
    "no_gitignore": "No .gitignore, so your junk is in the repo like a guest who never left.",
    "no_lockfile": "No lockfile. Every install is a gamble with your dependencies.",
    "deps_committed": "Dependencies committed to git. Your repo is carrying its own luggage.",
    "large_file": "A huge file committed to git. Git is not a hard drive, sweetheart.",
    "archived": "Archived repo. Even the maintainer gave up on this one.",
    "no_description": "No description. You made a project and didn't say what it does.",
    "todo_pile": "A pile of TODO and FIXME comments. You're still planning the code you already wrote.",
    "py_eval": "eval or exec on dynamic input. Congratulations, you invented a remote shell.",
    "py_shell_true": "subprocess with shell=True. Every input is now a command injection waiting to happen.",
    "py_os_system": "os.system calls. Shell strings in 2026, really?",
    "tls_verify_off": "Certificate verification switched off. The padlock is now decorative.",
    "yaml_unsafe": "yaml.load without a safe loader. You're trusting every YAML file with root access.",
    "py_pickle": "pickle.load on data you don't control. Pickle is a loaded gun.",
    "js_eval": "eval in JavaScript. Your users' browsers are now running your guesswork.",
    "innerhtml": "Raw innerHTML assignment. XSS called and it wants its bug back.",
    "react_dangerous_html": "dangerouslySetInnerHTML. The name is the only honest thing about it.",
    "sql_format": "SQL built with string formatting. Bobby Tables says hi.",
    "php_command_exec": "Shell commands built from variables in PHP. The server now takes orders from strangers.",
    "php_eval": "eval in PHP. The language's most famous way to hand over your server.",
    "php_sqli": "SQL glued together from request data. One apostrophe and the database is theirs.",
    "php_xss": "Request data echoed straight into the page. Every link is a script injection waiting to be shared.",
    "php_include": "include on user input. You let the visitor choose which file your server runs.",
    "php_unserialize": "unserialize on request data. Object injection with a bow on top.",
}


def make_finding(finding_id: str, severity: str, title: str, evidence: str, suggestion: str) -> dict:
    return {
        "id": finding_id,
        "severity": severity,
        "title": title,
        "evidence": evidence,
        "suggestion": suggestion,
    }


def redact(value: str) -> str:
    if len(value) <= 8:
        return "*" * len(value)
    return value[:4] + "****" + value[-2:]


# ---------- Repo tree checks (file names and paths only) ----------

TEST_NAME = re.compile(r"(^test_|_test\.(py|js|ts|jsx|tsx|go|rb)$|\.(test|spec)\.(js|jsx|ts|tsx)$)", re.I)
TEST_DIR_PARTS = {"test", "tests", "__tests__", "spec", "specs"}
DEP_DIRS = {"node_modules", ".venv", "venv", "__pycache__", ".idea", ".vs"}
FIXTURE_DIRS = {"test", "tests", "__tests__", "spec", "fixtures", "fixture", "testdata", "examples", "example"}
KEY_FILE = re.compile(r"\.(pem|key|p12|pfx)$|^id_(rsa|ed25519|ecdsa|dsa)$", re.I)
ENV_FILE = re.compile(r"^\.env(\..+)?$", re.I)
ENV_TEMPLATE = re.compile(r"\.(example|sample|template|dist)$", re.I)
LARGE_FILE_BYTES = 5 * 1024 * 1024


def tree_findings(tree: list[dict]) -> list[dict]:
    findings = []
    blobs = [e for e in tree if e.get("type") == "blob"]
    root_names = {PurePosixPath(e["path"]).name.lower() for e in blobs if "/" not in e["path"]}
    all_paths = [e["path"] for e in blobs]

    if not any(re.match(r"^readme(\.\w+)?$", n) for n in root_names):
        findings.append(make_finding("no_readme", "medium", "No README",
            "No README file at the repo root.",
            "Add a README with what the project does, how to run it and how to test it."))

    if not any(n.startswith(("license", "copying")) for n in root_names):
        findings.append(make_finding("no_license", "medium", "No license file",
            "No LICENSE file at the repo root.",
            "Add a LICENSE file so people know what they may do with the code."))

    if ".gitignore" not in root_names:
        findings.append(make_finding("no_gitignore", "medium", "No .gitignore",
            "No .gitignore at the repo root.",
            "Add a .gitignore for your language, so build output and local files stay out of git."))

    has_tests = any(
        TEST_NAME.search(PurePosixPath(p).name) or TEST_DIR_PARTS & {part.lower() for part in PurePosixPath(p).parts[:-1]}
        for p in all_paths
    )
    if not has_tests:
        findings.append(make_finding("no_tests", "medium", "No tests found",
            "No test files or test folders in the repo.",
            "Add a small test suite for the core logic and run it in CI."))

    if "package.json" in root_names and not root_names & {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}:
        findings.append(make_finding("no_lockfile", "medium", "No lockfile for Node dependencies",
            "package.json exists but no package-lock.json, yarn.lock or pnpm-lock.yaml.",
            "Commit the lockfile so every install gets the same dependency versions."))

    for path in all_paths:
        name = PurePosixPath(path).name
        if ENV_FILE.match(name) and not ENV_TEMPLATE.search(name):
            findings.append(make_finding("committed_env", "high", "Committed .env file",
                f"{path} is tracked by git.",
                "Remove it from git, add .env to .gitignore, and rotate any secret it contained."))
            break

    key_files = [p for p in all_paths if KEY_FILE.search(PurePosixPath(p).name)]
    fixture_keys = [p for p in key_files if FIXTURE_DIRS & {part.lower() for part in PurePosixPath(p).parts[:-1]}]
    real_keys = [p for p in key_files if p not in fixture_keys]
    if real_keys:
        findings.append(make_finding("committed_keys", "high", "Private key files committed",
            f"{real_keys[0]} is tracked by git" + (f" (+{len(real_keys) - 1} more)" if len(real_keys) > 1 else "") + ".",
            "Remove the key files from git, add them to .gitignore and rotate the keys."))
    if fixture_keys:
        findings.append(make_finding("fixture_keys", "low", "Key files in test fixtures",
            f"{fixture_keys[0]} is tracked" + (f" (+{len(fixture_keys) - 1} more)" if len(fixture_keys) > 1 else "") + ".",
            "Fine if they are throwaway test certificates. Make sure none are used outside tests."))

    dep_hits = [p for p in all_paths if DEP_DIRS & set(PurePosixPath(p).parts[:-1])]
    if dep_hits:
        findings.append(make_finding("deps_committed", "medium", "Dependencies or caches committed",
            f"{dep_hits[0]} is tracked" + (f" (+{len(dep_hits) - 1} more)" if len(dep_hits) > 1 else "") + ".",
            "Remove dependency and cache folders from git and add them to .gitignore."))

    large = [e for e in blobs if e.get("size", 0) > LARGE_FILE_BYTES]
    if large:
        findings.append(make_finding("large_file", "low", "Large file committed",
            f"{large[0]['path']} is {large[0]['size'] // (1024 * 1024)} MB.",
            "Move large binaries out of git, for example to releases or Git LFS."))

    return findings


def meta_findings(meta: dict) -> list[dict]:
    findings = []
    if meta.get("archived"):
        findings.append(make_finding("archived", "low", "Repository is archived",
            "The repo is marked archived on GitHub.",
            "If it is still used, unarchive it or move the active code to a new repo."))
    if not meta.get("description"):
        findings.append(make_finding("no_description", "low", "No repository description",
            "The GitHub repo has no description.",
            "Add a one-line description on GitHub so people know what it is."))
    return findings


# ---------- Content checks (file text) ----------

SECRET_PATTERNS = [
    ("secret", "AWS access key ID", re.compile(r"AKIA[0-9A-Z]{16}"), "high", None),
    ("secret", "GitHub token", re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"), "high", None),
    ("secret", "Google API key", re.compile(r"AIza[0-9A-Za-z_\-]{35}"), "high", None),
    ("secret", "Private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "high", None),
    ("secret", "Hard-coded secret", re.compile(
        r"""(?i)(api[_-]?key|secret|token|password|passwd)\s*[:=]\s*['"]([^'"\s]{12,})['"]"""
    ), "medium", "generic"),
]
PLACEHOLDER = re.compile(r"(?i)(your[_-]|example|placeholder|xxxx|changeme|dummy|<|\$\{|\{\{)")

CODE_RULES = [
    # (finding id, title, regex, severity, file extensions, suggestion)
    ("py_eval", "eval or exec on dynamic input", re.compile(r"(?<![\w.])(eval|exec)\("), "medium", (".py",),
     "Replace eval/exec with explicit parsing, for example ast.literal_eval or a lookup table."),
    ("py_shell_true", "subprocess with shell=True", re.compile(r"subprocess\.\w+\(.*shell\s*=\s*True"), "high", (".py",),
     "Pass a list of arguments and drop shell=True."),
    ("py_os_system", "os.system call", re.compile(r"os\.system\("), "medium", (".py",),
     "Use subprocess.run with a list of arguments."),
    ("tls_verify_off", "TLS certificate check disabled", re.compile(r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false"), "high",
     (".py", ".js", ".ts", ".jsx", ".tsx"), "Turn certificate verification back on and fix the certificate instead."),
    ("yaml_unsafe", "yaml.load without a safe loader", re.compile(r"yaml\.load\((?!.*(Safe|Loader))"), "medium", (".py",),
     "Use yaml.safe_load."),
    ("py_pickle", "pickle load", re.compile(r"pickle\.loads?\("), "medium", (".py",),
     "Do not unpickle untrusted data. Use JSON or another safe format."),
    ("js_eval", "eval in JavaScript", re.compile(r"(?<![\w.])eval\("), "medium", (".js", ".ts", ".jsx", ".tsx"),
     "Remove eval and use plain data lookups."),
    ("innerhtml", "Raw innerHTML assignment", re.compile(r"\.innerHTML\s*="), "medium", (".js", ".ts", ".jsx", ".tsx", ".html"),
     "Use textContent, or sanitize the HTML first."),
    ("react_dangerous_html", "dangerouslySetInnerHTML", re.compile(r"dangerouslySetInnerHTML"), "low", (".jsx", ".tsx"),
     "Sanitize the HTML or render it as text."),
    # PHP: patterns where request data or a variable reaches a dangerous function.
    ("php_command_exec", "Shell command built from a variable",
     re.compile(r"\b(system|exec|shell_exec|passthru|popen|proc_open)\s*\([^;]*\$"), "high", (".php",),
     "Never pass user input to a shell. Use escapeshellarg, or avoid the shell entirely."),
    ("php_eval", "eval in PHP", re.compile(r"\beval\s*\("), "medium", (".php",),
     "Remove eval. Parse the data explicitly instead."),
    ("php_sqli", "SQL built from variables or request data", re.compile(
        # 1) a variable inside a double-quoted SQL string, 2) SQL string concatenated with a variable,
        # 3) SQL on the same line as request data. Prepared statements ("... = ?") match none of these.
        r"""(?i)"[^"]*\b(select\s[^"]*\sfrom|insert\s+into|update\s+\w+\s+set|delete\s+from)\b[^"]*\$\w+"""
        r"""|\b(select|insert|update|delete)\b[^;]*["']\s*\.\s*\$\w+"""
        r"""|\b(select|insert|update|delete)\b[^;]*\$_(get|post|request|cookie)"""
    ), "high", (".php",),
     "Use prepared statements (PDO or mysqli with bound parameters)."),
    ("php_xss", "Request data echoed into the page", re.compile(
        r"\b(echo|print)\b[^;]*\$_(GET|POST|REQUEST|COOKIE)"
    ), "medium", (".php",),
     "Escape output with htmlspecialchars before printing it."),
    ("php_include", "File include from request data", re.compile(
        r"\b(include|require)(_once)?\b[^;]*\$_(GET|POST|REQUEST|COOKIE)"
    ), "high", (".php",),
     "Never include a path built from user input. Use a fixed allowlist."),
    ("php_unserialize", "unserialize on request data", re.compile(
        r"\bunserialize\s*\([^;]*\$_(GET|POST|REQUEST|COOKIE)"
    ), "high", (".php",),
     "Do not unserialize untrusted data. Use json_decode."),
    ("sql_format", "SQL built with string formatting", re.compile(
        r"""(?i)f["'](select|insert|update|delete)\b|["'](select|insert|update|delete)\b[^"']*["']\s*(\+|%|\.format\()"""
    ), "high", (".py", ".js", ".ts", ".jsx", ".tsx", ".php", ".rb", ".java", ".cs", ".go"),
     "Use parameterized queries instead of building SQL strings."),
]

TODO_PATTERN = re.compile(r"\b(TODO|FIXME)\b")
TODO_THRESHOLD = 5


def _ext(path: str) -> str:
    return PurePosixPath(path).suffix.lower()


def content_findings(files: dict[str, str]) -> list[dict]:
    findings = []

    # One finding per secret type, pointing at the first hit and counting the rest.
    secret_hits: dict[str, dict] = {}
    for path, text in files.items():
        for lineno, line in enumerate(text.splitlines(), start=1):
            for fid, title, pattern, severity, kind in SECRET_PATTERNS:
                for match in pattern.finditer(line):
                    value = match.group(2) if kind == "generic" and match.lastindex and match.lastindex >= 2 else match.group(0)
                    if kind == "generic" and PLACEHOLDER.search(value):
                        continue
                    entry = secret_hits.setdefault(title, {"severity": severity, "where": f"{path}:{lineno}", "value": value, "count": 0})
                    entry["count"] += 1
                    if severity == "high" and entry["severity"] != "high":
                        entry["severity"] = "high"

    for title, entry in secret_hits.items():
        more = f" (+{entry['count'] - 1} more)" if entry["count"] > 1 else ""
        findings.append(make_finding(
            "secret", entry["severity"], f"Secret found: {title}",
            f"{entry['where']} contains {redact(entry['value'])}{more}",
            "Remove the secret from the code, rotate it, and load it from an environment variable.",
        ))

    # One finding per rule, pointing at the first hit and counting the rest.
    for fid, title, pattern, severity, exts, suggestion in CODE_RULES:
        hits = []
        for path, text in files.items():
            if _ext(path) not in exts:
                continue
            for lineno, line in enumerate(text.splitlines(), start=1):
                if pattern.search(line):
                    hits.append(f"{path}:{lineno}")
        if hits:
            more = f" (+{len(hits) - 1} more)" if len(hits) > 1 else ""
            findings.append(make_finding(fid, severity, title, hits[0] + more, suggestion))

    todo_count = sum(len(TODO_PATTERN.findall(text)) for path, text in files.items() if _ext(path) in (
        ".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs", ".java", ".cpp", ".c", ".h", ".cs", ".php", ".rb"))
    if todo_count >= TODO_THRESHOLD:
        findings.append(make_finding("todo_pile", "low", f"{todo_count} TODO/FIXME markers",
            "Counted in the sampled code files.",
            "Turn the TODOs into tracked issues, or fix the ones that are small."))

    return findings


# ---------- Scoring and roast text ----------

def build_report(snapshot: dict) -> dict:
    findings = []
    findings += meta_findings(snapshot["meta"])
    findings += tree_findings(snapshot["tree"])
    findings += content_findings(snapshot["files"])

    # Keep one entry per id+evidence and sort by severity.
    order = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: order[f["severity"]])

    points = sum(SEVERITY_POINTS[f["severity"]] for f in findings)
    score = min(100, points)

    top = findings[:2]
    if top:
        roast = " ".join(QUIPS.get(f["id"], f"{f['title']}. The code is not as sharp as you think.") for f in top)
    elif snapshot.get("files_candidates", 0) > len(snapshot["files"]):
        roast = "No findings in the files I could read. Not all of them, so don't call it clean yet."
    else:
        roast = "Clean repo. Suspiciously clean. I'll be watching you."

    analysis = analyze(findings, "repo")

    return {
        "kind": "repo",
        "roast": roast,
        "score": score,
        "fault_count": len(findings),
        "suggestions": [f["suggestion"] for f in findings[:3]],
        "standards": [f["title"] for f in findings[:3]],
        "findings": findings,
        "attacks": analysis["attacks"],
        "categories": analysis["categories"],
        "severity": analysis["severity"],
        "source": "checks",
        "truncated": snapshot.get("truncated", False),
        "files_scanned": len(snapshot["files"]),
        "files_total": snapshot.get("files_candidates", len(snapshot["files"])),
    }
