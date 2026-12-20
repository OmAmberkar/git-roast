"""
Passive security check of a deployed website.

What it does: a few ordinary GET requests (the home page, an HTTP variant, a
CORS probe, and a short list of well-known sensitive paths), a read of the
TLS certificate, and a same-site crawl of up to 15 pages with a check of up
to 40 more internal links (see pagecheck.py). What it does not do: exploit
anything, guess passwords, fuzz inputs, log in, or submit forms.

Safety rules baked in:
  - http and https only, on ports 80, 443, 8080 and 8443.
  - The hostname is resolved and every address must be public. Loopback,
    private, link-local and reserved ranges are refused, so this cannot be
    used to reach the server's own network (SSRF).
  - We connect to the address we validated, not to a second DNS lookup, so a
    rebinding trick cannot swap it afterwards.
  - Redirects are followed by hand, at most 4, and every hop is validated.
  - Response bodies are capped. Timeouts are short.
"""
import re
import ssl
import time
import socket
import ipaddress
import http.client
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor

from attacks import analyze, SEVERITY_POINTS, SEVERITY_ORDER
from pagecheck import crawl_site, crawl_findings

ALLOWED_PORTS = {80, 443, 8080, 8443}
MAX_BODY = 300_000
TIMEOUT = 8
MAX_REDIRECTS = 4
USER_AGENT = "Git-Roast-SecurityCheck/1.0 (passive header and exposure check)"
BLOCKED_SUFFIXES = (".local", ".internal", ".localdomain", ".lan", ".home.arpa", ".corp", ".intranet")
SESSION_COOKIE = re.compile(r"(sess|sid|auth|token|jwt|login|session)", re.I)


class SiteError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


# ---------- Target validation ----------

def parse_target(raw: str) -> dict:
    """Validate a user-supplied URL. Raises SiteError for anything unsafe."""
    value = (raw or "").strip()
    if not value or len(value) > 2048:
        raise SiteError(400, "INVALID_SITE_URL")
    if "://" not in value:
        value = "https://" + value
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        raise SiteError(400, "INVALID_SITE_URL")
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise SiteError(400, "INVALID_SITE_URL")
    if parts.username or parts.password or "@" in parts.netloc:
        raise SiteError(400, "INVALID_SITE_URL")

    host = parts.hostname.lower().rstrip(".")
    if len(host) > 253 or host == "localhost" or host.endswith(BLOCKED_SUFFIXES):
        raise SiteError(400, "TARGET_NOT_PUBLIC")
    port = port or (443 if parts.scheme == "https" else 80)
    if port not in ALLOWED_PORTS:
        raise SiteError(400, "PORT_NOT_ALLOWED")

    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    if not re.fullmatch(r"[\x21-\x7e]+", path):
        raise SiteError(400, "INVALID_SITE_URL")
    resolve_public(host, port)  # raises if the host is not a public address
    return {"scheme": parts.scheme, "host": host, "port": port, "path": path}


def resolve_public(host: str, port: int) -> list[tuple[int, str]]:
    """Resolve host and require every address to be public. Returns (family, ip) pairs."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise SiteError(400, "HOST_NOT_FOUND")
    addresses = []
    for family, _, _, _, sockaddr in infos:
        ip = sockaddr[0].split("%")[0]
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            raise SiteError(400, "TARGET_NOT_PUBLIC")
        if getattr(addr, "ipv4_mapped", None):
            addr = addr.ipv4_mapped
        if not addr.is_global:
            raise SiteError(400, "TARGET_NOT_PUBLIC")
        addresses.append((family, ip))
    if not addresses:
        raise SiteError(400, "HOST_NOT_FOUND")
    return addresses


# ---------- Network ----------

def _trusted_context() -> ssl.SSLContext:
    """TLS context that trusts the same CA bundle as the requests library (certifi).
    Using the OS store alone made valid certificates look untrusted on some machines,
    and wrongly telling someone their certificate is broken is worse than saying nothing."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _connect(host: str, port: int) -> socket.socket:
    last = None
    for family, ip in resolve_public(host, port):
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(TIMEOUT)
        try:
            sock.connect((ip, port))
            return sock
        except OSError as e:
            last = e
            sock.close()
    raise SiteError(502, "CONNECTION_FAILED")


def _request(scheme: str, host: str, port: int, path: str, extra_headers: dict | None = None) -> dict:
    """One GET. Returns status, headers (list, duplicates kept), body and TLS info."""
    started = time.time()
    sock = _connect(host, port)
    tls = None
    try:
        if scheme == "https":
            tls = {"verified": True, "error": None}
            try:
                ctx = _trusted_context()
                conn = ctx.wrap_socket(sock, server_hostname=host)
            except ssl.SSLCertVerificationError as e:
                # Report it, then continue the check without verification.
                tls = {"verified": False, "error": e.verify_message or str(e)}
                sock.close()
                sock = _connect(host, port)
                ctx = _trusted_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                conn = ctx.wrap_socket(sock, server_hostname=host)
            except ssl.SSLError as e:
                raise SiteError(502, "TLS_HANDSHAKE_FAILED")
            tls["version"] = conn.version()
            cert = conn.getpeercert() if tls["verified"] else {}
            if cert:
                issuer = dict(x[0] for x in cert.get("issuer", ()))
                tls["issuer"] = issuer.get("organizationName") or issuer.get("commonName")
                try:
                    tls["days_left"] = int((ssl.cert_time_to_seconds(cert["notAfter"]) - time.time()) // 86400)
                except (KeyError, ValueError):
                    pass
        else:
            conn = sock

        host_header = host if port in (80, 443) else f"{host}:{port}"
        if ":" in host:
            host_header = f"[{host}]"
        lines = [
            f"GET {path} HTTP/1.1",
            f"Host: {host_header}",
            f"User-Agent: {USER_AGENT}",
            "Accept: */*",
            "Accept-Encoding: identity",
            "Connection: close",
        ]
        for k, v in (extra_headers or {}).items():
            lines.append(f"{k}: {v}")
        conn.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("ascii"))

        resp = http.client.HTTPResponse(conn)
        resp.begin()
        body = resp.read(MAX_BODY)
        headers = [(k.lower(), v) for k, v in resp.getheaders()]
        return {
            "status": resp.status,
            "headers": headers,
            "body": body,
            "tls": tls,
            "scheme": scheme, "host": host, "port": port, "path": path,
            "ms": int((time.time() - started) * 1000),
        }
    except SiteError:
        raise
    except (OSError, http.client.HTTPException, ValueError):
        raise SiteError(502, "REQUEST_FAILED")
    finally:
        try:
            sock.close()
        except OSError:
            pass


def _header(resp: dict, name: str) -> str | None:
    for k, v in resp["headers"]:
        if k == name:
            return v
    return None


def _fetch_following(target: dict, extra_headers: dict | None = None) -> dict:
    """GET the target and follow redirects by hand, validating every hop."""
    current = dict(target)
    for _ in range(MAX_REDIRECTS + 1):
        resp = _request(current["scheme"], current["host"], current["port"], current["path"], extra_headers)
        location = _header(resp, "location")
        if resp["status"] in (301, 302, 303, 307, 308) and location:
            if location.startswith("/"):
                location = f"{current['scheme']}://{current['host']}:{current['port']}{location}"
            try:
                current = parse_target(location)
            except SiteError:
                return resp  # redirect to somewhere we refuse to visit: stop here
            continue
        return resp
    raise SiteError(502, "TOO_MANY_REDIRECTS")


# ---------- Exposure probes ----------

ENV_LINE = re.compile(rb"(?m)^[A-Z][A-Z0-9_]{2,}\s*=\s*\S+")
PROBES = [
    ("/.env", "exposed_env", "high", lambda b, ct: bool(ENV_LINE.search(b)) and b"<html" not in b[:300].lower()),
    ("/.git/HEAD", "exposed_git", "high", lambda b, ct: b.startswith(b"ref:")),
    ("/.git/config", "exposed_git", "high", lambda b, ct: b"[core]" in b),
    ("/phpinfo.php", "exposed_misc", "medium", lambda b, ct: b"phpinfo()" in b or b"PHP Version" in b),
    ("/server-status", "exposed_misc", "medium", lambda b, ct: b"Apache Server Status" in b),
    ("/.DS_Store", "exposed_misc", "low", lambda b, ct: b.startswith(b"\x00\x00\x00\x01Bud1")),
    ("/.well-known/security.txt", "security_txt", "low", lambda b, ct: b"contact:" in b.lower()),
]


def _probe(origin: dict, probe: tuple) -> dict | None:
    path, finding_id, severity, matches = probe
    try:
        resp = _request(origin["scheme"], origin["host"], origin["port"], path)
    except SiteError:
        return None
    if resp["status"] != 200:
        return None
    ct = _header(resp, "content-type") or ""
    if matches(resp["body"], ct):
        return {"path": path, "id": finding_id, "severity": severity, "size": len(resp["body"])}
    return None


# ---------- Findings (pure logic, no network) ----------

def _finding(fid: str, severity: str, title: str, evidence: str, suggestion: str) -> dict:
    return {"id": fid, "severity": severity, "title": title, "evidence": evidence, "suggestion": suggestion}


def evaluate(main: dict, http_probe: dict | None, cors_probe: dict | None, hits: list[dict]) -> list[dict]:
    """Turn collected responses into findings. Takes plain dicts so it can be tested offline."""
    findings = []
    https = main["scheme"] == "https"
    hdr = lambda name: _header(main, name)  # noqa: E731

    if not https:
        findings.append(_finding("no_https", "high", "Site is served over plain HTTP",
            f"Final URL uses http on port {main['port']}.",
            "Install a TLS certificate (free with Let's Encrypt) and redirect all HTTP traffic to HTTPS."))

    tls = main.get("tls") or {}
    if https and not tls.get("verified", True):
        reason = tls.get("error") or "certificate could not be verified"
        fid = "cert_expired" if "expired" in reason.lower() else "cert_invalid"
        findings.append(_finding(fid, "high", "TLS certificate is not trusted", reason,
            "Install a valid certificate from a trusted authority that matches the domain, and renew it before it expires."))
    elif https and isinstance(tls.get("days_left"), int) and tls["days_left"] <= 30:
        sev = "medium" if tls["days_left"] <= 14 else "low"
        findings.append(_finding("cert_expiring", sev, "TLS certificate expires soon",
            f"{tls['days_left']} days left.", "Automate renewal (certbot, or your host's managed certificates)."))

    if https and http_probe is not None:
        location = _header(http_probe, "location") or ""
        redirected = http_probe["status"] in (301, 302, 307, 308) and location.lower().startswith("https://")
        if not redirected and http_probe["status"] < 400:
            findings.append(_finding("http_no_redirect", "medium", "HTTP does not redirect to HTTPS",
                f"http://{main['host']}/ answered {http_probe['status']} without redirecting.",
                "Redirect every HTTP request to HTTPS with a 301."))

    if https:
        hsts = hdr("strict-transport-security")
        if not hsts:
            findings.append(_finding("no_hsts", "medium", "No HSTS header", "Strict-Transport-Security is missing.",
                "Send Strict-Transport-Security: max-age=31536000; includeSubDomains."))
        else:
            m = re.search(r"max-age=(\d+)", hsts, re.I)
            if not m or int(m.group(1)) < 15_552_000:
                findings.append(_finding("no_hsts", "low", "HSTS max-age is too short", hsts[:120],
                    "Use max-age of at least 15552000 (180 days), ideally one year."))

    csp = hdr("content-security-policy")
    if not csp:
        findings.append(_finding("no_csp", "medium", "No Content-Security-Policy",
            "The response has no Content-Security-Policy header.",
            "Add a Content-Security-Policy that limits where scripts can load from, and avoid 'unsafe-inline'."))
    else:
        script_src = re.search(r"(?:script-src|default-src)([^;]*)", csp, re.I)
        scope = script_src.group(1) if script_src else ""
        if "unsafe-inline" in scope or "unsafe-eval" in scope or re.search(r"(^|\s)\*(\s|$)", scope):
            findings.append(_finding("weak_csp", "low", "Content-Security-Policy allows unsafe scripts",
                csp[:160], "Remove 'unsafe-inline', 'unsafe-eval' and wildcard sources from script-src."))

    xfo = hdr("x-frame-options")
    if not xfo and not (csp and "frame-ancestors" in csp.lower()):
        findings.append(_finding("no_frame_protection", "medium", "Page can be framed by other sites",
            "No X-Frame-Options and no CSP frame-ancestors.",
            "Send X-Frame-Options: DENY, or Content-Security-Policy: frame-ancestors 'none'."))

    if (hdr("x-content-type-options") or "").lower() != "nosniff":
        findings.append(_finding("no_xcto", "low", "No X-Content-Type-Options",
            "Browsers may guess file types.", "Send X-Content-Type-Options: nosniff."))

    if not hdr("referrer-policy"):
        findings.append(_finding("no_referrer_policy", "low", "No Referrer-Policy",
            "Full URLs are sent to other sites as the referrer.", "Send Referrer-Policy: strict-origin-when-cross-origin."))

    server = hdr("server") or ""
    if re.search(r"\d", server):
        findings.append(_finding("server_banner", "low", "Server version is disclosed", f"Server: {server[:80]}",
            "Hide the version number (server_tokens off in nginx, ServerTokens Prod in Apache)."))
    if hdr("x-powered-by"):
        findings.append(_finding("powered_by", "low", "Framework is disclosed", f"X-Powered-By: {hdr('x-powered-by')[:80]}",
            "Remove the X-Powered-By header."))

    # Cookies
    cookies = [v for k, v in main["headers"] if k == "set-cookie"]
    missing = {"secure": [], "httponly": [], "samesite": []}
    session_like = False
    for raw in cookies:
        name = raw.split("=", 1)[0].strip()
        attrs = {a.strip().split("=", 1)[0].lower() for a in raw.split(";")[1:]}
        if SESSION_COOKIE.search(name):
            session_like = True
        if https and "secure" not in attrs:
            missing["secure"].append(name)
        if "httponly" not in attrs:
            missing["httponly"].append(name)
        if "samesite" not in attrs:
            missing["samesite"].append(name)
    sev = "medium" if session_like else "low"
    if missing["secure"]:
        findings.append(_finding("cookie_no_secure", sev, "Cookies without the Secure flag",
            ", ".join(missing["secure"][:5]), "Set the Secure attribute so cookies are never sent over HTTP."))
    if missing["httponly"]:
        findings.append(_finding("cookie_no_httponly", sev, "Cookies without HttpOnly",
            ", ".join(missing["httponly"][:5]), "Set HttpOnly so scripts cannot read session cookies."))
    if missing["samesite"]:
        findings.append(_finding("cookie_no_samesite", "low", "Cookies without SameSite",
            ", ".join(missing["samesite"][:5]), "Set SameSite=Lax (or Strict) on every cookie."))

    # CORS
    if cors_probe is not None:
        acao = _header(cors_probe, "access-control-allow-origin")
        acac = (_header(cors_probe, "access-control-allow-credentials") or "").lower() == "true"
        if acao == "https://git-roast-probe.example":
            sev = "high" if acac else "medium"
            findings.append(_finding("cors_wildcard", sev, "CORS reflects any origin",
                f"Access-Control-Allow-Origin echoed an unknown origin{' with credentials' if acac else ''}.",
                "Allow a fixed list of trusted origins instead of reflecting the request's Origin."))
        elif acao == "*":
            findings.append(_finding("cors_wildcard", "low", "CORS allows every origin",
                "Access-Control-Allow-Origin: *", "Fine for fully public data. Otherwise restrict it to trusted origins."))

    # Mixed content
    if https:
        text = main["body"].decode("utf-8", "ignore")
        refs = re.findall(r"<(script|iframe|link|img)\b[^>]*?(?:src|href)=[\"'](http://[^\"']+)", text, re.I)
        if refs:
            active = any(tag.lower() in ("script", "iframe", "link") for tag, _ in refs)
            findings.append(_finding("mixed_content", "medium" if active else "low",
                "HTTPS page loads resources over HTTP", ", ".join(u for _, u in refs[:3])[:200],
                "Load every script, stylesheet, frame and image over https://."))

    # Exposed paths
    seen = set()
    security_txt = False
    for hit in hits:
        if hit["id"] == "security_txt":
            security_txt = True
            continue
        title = {"exposed_env": "A .env file is publicly readable",
                 "exposed_git": "The .git folder is publicly readable",
                 "exposed_misc": "A sensitive file is publicly readable"}[hit["id"]]
        key = (hit["id"], hit["path"])
        if key in seen:
            continue
        seen.add(key)
        findings.append(_finding(hit["id"], hit["severity"], title,
            f"GET {hit['path']} returned {hit['size']} bytes of sensitive content (values not shown).",
            "Remove the file from the web root now, block dotfiles in the server config, and rotate anything it contained."))
    if not security_txt:
        findings.append(_finding("no_security_txt", "low", "No security.txt",
            "/.well-known/security.txt is missing.", "Publish a security.txt so researchers know where to report bugs."))

    findings.sort(key=lambda f: SEVERITY_ORDER[f["severity"]])
    return findings


SITE_QUIPS = {
    "exposed_env": "Your .env file is public. Congratulations, you published your own keys.",
    "exposed_git": "The .git folder is downloadable. Your source code is free to anyone who asks.",
    "no_https": "No HTTPS in this decade. Every password crosses the network in plain text.",
    "cert_expired": "The certificate expired. Browsers are waving red flags at your visitors.",
    "cert_invalid": "The TLS certificate is not trusted. The padlock is a decoration.",
    "cors_wildcard": "CORS lets any website read your responses. Open house for data thieves.",
    "no_csp": "No Content-Security-Policy. One injected script and it's their site now.",
    "no_frame_protection": "Anyone can frame your site. Clickjacking is a gift-wrapped afternoon project.",
    "no_hsts": "No HSTS, so attackers can quietly keep visitors on plain HTTP.",
    "http_no_redirect": "HTTP is still open and does not redirect. Half your visitors never get the padlock.",
    "cookie_no_secure": "Session cookies travel without the Secure flag. They can leave over HTTP.",
    "cookie_no_httponly": "Session cookies are readable by scripts. One XSS bug ends the session.",
    "mixed_content": "An HTTPS page loading HTTP resources. The padlock is lying.",
    "exposed_misc": "A sensitive file is public. Scanners find this in seconds.",
    "cert_expiring": "The certificate is about to expire. Hope someone is watching the calendar.",
}


def build_site_report(target: dict, main: dict, findings: list[dict], crawl: dict | None = None) -> dict:
    points = sum(SEVERITY_POINTS[f["severity"]] for f in findings)
    top = findings[:2]
    if top:
        roast = " ".join(SITE_QUIPS.get(f["id"], f"{f['title']}. Attackers noticed before you did.") for f in top)
    else:
        roast = ("No obvious holes from the outside. Either you are careful or you are hiding something. "
                 "This was headers and the obvious doors, not your application logic.")
    analysis = analyze(findings, "site")
    tls = main.get("tls") or {}
    return {
        "kind": "site",
        "roast": roast,
        "score": min(100, points),
        "fault_count": len(findings),
        "suggestions": [f["suggestion"] for f in findings[:3]],
        "standards": [f["title"] for f in findings[:3]],
        "findings": findings,
        "attacks": analysis["attacks"],
        "categories": analysis["categories"],
        "severity": analysis["severity"],
        "source": "checks",
        "truncated": False,
        "target": {
            "name": target["host"],
            "url": f"{main['scheme']}://{main['host']}" + ("" if main["port"] in (80, 443) else f":{main['port']}"),
        },
        "meta": {
            "status": main["status"],
            "server": _header(main, "server"),
            "tls_version": tls.get("version"),
            "tls_issuer": tls.get("issuer"),
            "cert_days_left": tls.get("days_left"),
            "response_ms": main["ms"],
            "pages_checked": crawl["pages_checked"] if crawl else 0,
            "links_checked": crawl["links_checked"] if crawl else 0,
        },
    }


# ---------- Orchestration ----------

def scan_site(raw_url: str, on_progress=None) -> dict:
    def report(pct: int, stage: str):
        if on_progress:
            on_progress(pct, stage)

    report(5, "Validating target")
    target = parse_target(raw_url)

    report(15, "Connecting")
    main = _fetch_following(target)

    origin = {"scheme": main["scheme"], "host": main["host"], "port": main["port"]}

    report(40, "Reading security headers")
    http_probe = None
    if main["scheme"] == "https" and main["port"] == 443:
        try:
            http_probe = _request("http", main["host"], 80, "/")
        except SiteError:
            http_probe = None  # port 80 closed is fine

    report(55, "Testing cookies and CORS")
    try:
        cors_probe = _request(main["scheme"], main["host"], main["port"], main["path"],
                              {"Origin": "https://git-roast-probe.example"})
    except SiteError:
        cors_probe = None

    report(70, "Probing for exposed files")
    with ThreadPoolExecutor(max_workers=4) as pool:
        hits = [h for h in pool.map(lambda p: _probe(origin, p), PROBES) if h]

    report(85, "Crawling pages")

    def fetch_page(path: str):
        try:
            return _request(origin["scheme"], origin["host"], origin["port"], path)
        except SiteError:
            return None

    crawl = crawl_site(origin, fetch_page, main["path"] or "/")

    report(90, "Building the report")
    findings = evaluate(main, http_probe, cors_probe, hits) + crawl_findings(crawl)
    findings.sort(key=lambda f: SEVERITY_ORDER[f["severity"]])
    return build_site_report(target, main, findings, crawl)
