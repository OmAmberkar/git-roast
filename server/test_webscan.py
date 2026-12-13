"""Offline tests for the site scanner: target safety and finding logic. No network needed."""
import unittest

from webscan import parse_target, evaluate, build_site_report, SiteError
from attacks import analyze


def response(headers=None, body=b"", status=200, scheme="https", tls=None, port=443):
    return {
        "status": status,
        "headers": [(k.lower(), v) for k, v in (headers or [])],
        "body": body,
        "tls": tls if tls is not None else {"verified": True, "error": None, "version": "TLSv1.3", "days_left": 200},
        "scheme": scheme, "host": "example.com", "port": port, "path": "/", "ms": 120,
    }


GOOD_HEADERS = [
    ("Strict-Transport-Security", "max-age=31536000; includeSubDomains"),
    ("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
]
SECURITY_TXT_HIT = {"path": "/.well-known/security.txt", "id": "security_txt", "severity": "low", "size": 40}
REDIRECT_PROBE = response([("Location", "https://example.com/")], status=301, scheme="http", tls=None, port=80)


def ids(findings):
    return {f["id"] for f in findings}


class TargetSafety(unittest.TestCase):
    def refused(self, url, detail):
        with self.assertRaises(SiteError) as ctx:
            parse_target(url)
        self.assertEqual(ctx.exception.detail, detail)

    def test_loopback_private_and_metadata_addresses_are_refused(self):
        for url in ("http://127.0.0.1", "https://10.0.0.5", "http://192.168.1.1", "http://172.16.0.9",
                    "http://169.254.169.254/latest/meta-data", "http://[::1]/", "http://0.0.0.0"):
            self.refused(url, "TARGET_NOT_PUBLIC")

    def test_local_names_are_refused(self):
        for url in ("http://localhost", "https://printer.local", "https://db.internal"):
            self.refused(url, "TARGET_NOT_PUBLIC")

    def test_bad_schemes_credentials_and_ports(self):
        self.refused("ftp://example.com", "INVALID_SITE_URL")
        self.refused("https://user:pass@example.com", "INVALID_SITE_URL")
        self.refused("https://example.com:22", "PORT_NOT_ALLOWED")
        self.refused("", "INVALID_SITE_URL")

    def test_header_injection_in_path_is_refused(self):
        self.refused("https://8.8.8.8/a b", "INVALID_SITE_URL")

    def test_public_ip_is_accepted_and_scheme_defaults(self):
        target = parse_target("8.8.8.8")
        self.assertEqual((target["scheme"], target["port"], target["path"]), ("https", 443, "/"))


class FindingLogic(unittest.TestCase):
    def test_well_configured_site_only_misses_nothing_important(self):
        found = evaluate(response(GOOD_HEADERS), REDIRECT_PROBE, None, [SECURITY_TXT_HIT])
        self.assertEqual(found, [])

    def test_missing_headers_are_reported(self):
        found = ids(evaluate(response([]), REDIRECT_PROBE, None, [SECURITY_TXT_HIT]))
        self.assertTrue({"no_hsts", "no_csp", "no_frame_protection", "no_xcto", "no_referrer_policy"} <= found)

    def test_plain_http_is_high(self):
        found = evaluate(response(GOOD_HEADERS, scheme="http", tls=None, port=80), None, None, [SECURITY_TXT_HIT])
        self.assertEqual(found[0]["id"], "no_https")
        self.assertEqual(found[0]["severity"], "high")

    def test_http_that_does_not_redirect_is_flagged(self):
        open_http = response(status=200, scheme="http", tls=None, port=80)
        found = ids(evaluate(response(GOOD_HEADERS), open_http, None, [SECURITY_TXT_HIT]))
        self.assertIn("http_no_redirect", found)

    def test_invalid_and_expired_certificates(self):
        bad = response(GOOD_HEADERS, tls={"verified": False, "error": "certificate has expired"})
        self.assertIn("cert_expired", ids(evaluate(bad, REDIRECT_PROBE, None, [SECURITY_TXT_HIT])))
        soon = response(GOOD_HEADERS, tls={"verified": True, "days_left": 9})
        found = evaluate(soon, REDIRECT_PROBE, None, [SECURITY_TXT_HIT])
        self.assertEqual(found[0]["id"], "cert_expiring")
        self.assertEqual(found[0]["severity"], "medium")

    def test_cookie_flags(self):
        cookies = GOOD_HEADERS + [("Set-Cookie", "sessionid=abc; Path=/")]
        found = {f["id"]: f for f in evaluate(response(cookies), REDIRECT_PROBE, None, [SECURITY_TXT_HIT])}
        self.assertEqual(found["cookie_no_secure"]["severity"], "medium")
        self.assertIn("cookie_no_httponly", found)
        self.assertIn("cookie_no_samesite", found)
        good = GOOD_HEADERS + [("Set-Cookie", "sessionid=abc; Secure; HttpOnly; SameSite=Lax")]
        self.assertEqual(evaluate(response(good), REDIRECT_PROBE, None, [SECURITY_TXT_HIT]), [])

    def test_cors_reflection_with_credentials_is_high(self):
        probe = response([("Access-Control-Allow-Origin", "https://git-roast-probe.example"),
                          ("Access-Control-Allow-Credentials", "true")])
        found = {f["id"]: f for f in evaluate(response(GOOD_HEADERS), REDIRECT_PROBE, probe, [SECURITY_TXT_HIT])}
        self.assertEqual(found["cors_wildcard"]["severity"], "high")

    def test_banner_and_mixed_content(self):
        page = response(GOOD_HEADERS + [("Server", "nginx/1.18.0"), ("X-Powered-By", "Express")],
                        body=b'<script src="http://cdn.example.net/a.js"></script>')
        found = {f["id"]: f for f in evaluate(page, REDIRECT_PROBE, None, [SECURITY_TXT_HIT])}
        self.assertIn("server_banner", found)
        self.assertIn("powered_by", found)
        self.assertEqual(found["mixed_content"]["severity"], "medium")

    def test_exposed_files_are_high_and_never_show_values(self):
        hit = {"path": "/.env", "id": "exposed_env", "severity": "high", "size": 120}
        found = evaluate(response(GOOD_HEADERS), REDIRECT_PROBE, None, [hit, SECURITY_TXT_HIT])
        self.assertEqual(found[0]["id"], "exposed_env")
        self.assertNotIn("=", found[0]["evidence"])

    def test_missing_security_txt_is_low(self):
        found = {f["id"]: f for f in evaluate(response(GOOD_HEADERS), REDIRECT_PROBE, None, [])}
        self.assertEqual(found["no_security_txt"]["severity"], "low")


class ReportShape(unittest.TestCase):
    def test_report_has_attacks_categories_and_target(self):
        main = response([("Server", "Apache/2.4.1")])
        findings = evaluate(main, REDIRECT_PROBE, None, [])
        report = build_site_report({"host": "example.com"}, main, findings)
        self.assertEqual(report["kind"], "site")
        self.assertEqual(report["target"]["name"], "example.com")
        self.assertGreater(len(report["attacks"]), 0)
        self.assertEqual([c["key"] for c in report["categories"]], ["transport", "browser", "session", "exposure"])
        self.assertEqual(sum(report["severity"].values()), report["fault_count"])
        for attack in report["attacks"]:
            self.assertTrue(attack["how"] and attack["owasp"] and attack["cwe"])

    def test_analyze_groups_findings_by_attack(self):
        findings = [
            {"id": "py_eval", "severity": "high", "title": "t", "evidence": "e", "suggestion": "s"},
            {"id": "js_eval", "severity": "medium", "title": "t", "evidence": "e", "suggestion": "s"},
            {"id": "no_readme", "severity": "low", "title": "t", "evidence": "e", "suggestion": "s"},
        ]
        result = analyze(findings, "repo")
        self.assertEqual(len(result["attacks"]), 1)
        self.assertEqual(result["attacks"][0]["id"], "rce")
        self.assertEqual(result["attacks"][0]["severity"], "high")
        self.assertEqual(result["attacks"][0]["via"], ["py_eval", "js_eval"])
        by_key = {c["key"]: c for c in result["categories"]}
        self.assertEqual(by_key["code"]["count"], 2)
        self.assertEqual(by_key["hygiene"]["count"], 1)
        self.assertEqual(result["severity"], {"high": 1, "medium": 1, "low": 1})


if __name__ == "__main__":
    unittest.main()
