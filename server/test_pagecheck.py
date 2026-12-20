"""Offline tests for the page crawler and on-page checks. No network needed."""
import unittest

from pagecheck import parse_page, internal_path, crawl_site, crawl_findings, MAX_PAGES

ORIGIN = {"scheme": "https", "host": "example.com", "port": 443}

GOOD_PAGE = b"""<!doctype html><html lang="en"><head>
<title>Home</title><meta name="description" content="Hello">
<meta name="viewport" content="width=device-width"></head>
<body><h1>Welcome</h1><img src="a.png" alt="A"><a href="/about">About</a></body></html>"""

BAD_PAGE = b"""<html><head></head><body><h1>One</h1><h1>Two</h1>
<img src="b.png"><a href="/missing">Missing</a><a href="https://other.test/">Away</a>
<a href="mailto:me@example.com">Mail</a><a href="/logout">Logout</a></body></html>"""


def page(body: bytes, status: int = 200, ctype: str = "text/html; charset=utf-8"):
    return {"status": status, "headers": [("content-type", ctype)], "body": body}


class ParsePageTests(unittest.TestCase):
    def test_good_page_passes_every_check(self):
        facts = parse_page(GOOD_PAGE.decode())
        self.assertTrue(facts["has_title"])
        self.assertTrue(facts["has_description"])
        self.assertEqual(facts["h1_count"], 1)
        self.assertTrue(facts["has_lang"])
        self.assertTrue(facts["has_viewport"])
        self.assertEqual(facts["imgs_without_alt"], 0)

    def test_bad_page_fails_checks(self):
        facts = parse_page(BAD_PAGE.decode())
        self.assertFalse(facts["has_title"])
        self.assertFalse(facts["has_description"])
        self.assertEqual(facts["h1_count"], 2)
        self.assertFalse(facts["has_lang"])
        self.assertFalse(facts["has_viewport"])
        self.assertEqual(facts["imgs_without_alt"], 1)

    def test_broken_html_does_not_raise(self):
        facts = parse_page("<html><title>unclosed <h1><<<>>")
        self.assertIn("links", facts)


class InternalPathTests(unittest.TestCase):
    def test_relative_and_absolute_same_site(self):
        self.assertEqual(internal_path("https://example.com/a", "/b?x=1", "example.com", "https"), "/b")
        self.assertEqual(internal_path("https://example.com/a", "c", "example.com", "https"), "/c")

    def test_other_hosts_and_schemes_are_skipped(self):
        self.assertIsNone(internal_path("https://example.com/", "https://other.test/", "example.com", "https"))
        self.assertIsNone(internal_path("https://example.com/", "http://example.com/", "example.com", "https"))
        self.assertIsNone(internal_path("https://example.com/", "mailto:a@b.c", "example.com", "https"))
        self.assertIsNone(internal_path("https://example.com/", "#top", "example.com", "https"))

    def test_state_changing_links_are_never_followed(self):
        self.assertIsNone(internal_path("https://example.com/", "/logout", "example.com", "https"))
        self.assertIsNone(internal_path("https://example.com/", "/account/delete", "example.com", "https"))


class CrawlTests(unittest.TestCase):
    def test_follows_links_and_finds_broken_ones(self):
        site = {
            "/": page(b'<html lang="en"><head><title>x</title><meta name="description" content="d">'
                      b'<meta name="viewport" content="w"></head><body><h1>x</h1>'
                      b'<a href="/about">a</a><a href="/gone">g</a></body></html>'),
            "/about": page(GOOD_PAGE),
            "/gone": page(b"not found", status=404, ctype="text/plain"),
        }
        result = crawl_site(ORIGIN, lambda p: site.get(p), "/")
        self.assertEqual(result["pages_checked"], 3)
        self.assertEqual(len(result["pages"]), 2)
        self.assertEqual(result["broken"], [{"path": "/gone", "status": 404, "found_on": "/"}])

    def test_page_limit_is_respected(self):
        def fetch(path):
            n = int(path.strip("/") or 0)
            body = f'<html lang="en"><a href="/{n + 1}">next</a></html>'.encode()
            return page(body)
        result = crawl_site(ORIGIN, fetch, "/0")
        self.assertLessEqual(len(result["pages"]), MAX_PAGES)

    def test_failed_requests_are_skipped_not_fatal(self):
        result = crawl_site(ORIGIN, lambda p: None, "/")
        self.assertEqual(result["pages"], [])
        self.assertEqual(result["broken"], [])


class FindingTests(unittest.TestCase):
    def test_findings_group_by_problem(self):
        result = {
            "pages": [parse_page(BAD_PAGE.decode())] ,
            "broken": [{"path": "/missing", "status": 404, "found_on": "/"}],
        }
        result["pages"][0]["path"] = "/"
        ids = {f["id"] for f in crawl_findings(result)}
        self.assertIn("broken_link", ids)
        self.assertIn("page_no_title", ids)
        self.assertIn("page_multiple_h1", ids)
        self.assertIn("no_viewport", ids)
        self.assertIn("img_no_alt", ids)

    def test_clean_site_has_no_findings(self):
        result = {"pages": [dict(parse_page(GOOD_PAGE.decode()), path="/")], "broken": []}
        self.assertEqual(crawl_findings(result), [])


if __name__ == "__main__":
    unittest.main()
