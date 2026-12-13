"""Offline tests for the deterministic checks. Run: python -m unittest test_checks -v"""
import unittest

from checks import build_report, redact


def snap(paths=(), files=None, meta=None, truncated=False):
    tree = [{"path": p, "type": "blob", "size": 10} for p in paths]
    return {
        "meta": {"archived": False, "description": "A project", "default_branch": "main", "license": "MIT", **(meta or {})},
        "tree": tree,
        "truncated": truncated,
        "readme_path": "README.md" if "README.md" in paths else None,
        "files": files or {},
    }


def ids(report):
    return {f["id"] for f in report["findings"]}


class TreeChecks(unittest.TestCase):
    def test_clean_repo_has_no_tree_findings(self):
        r = build_report(snap(
            paths=["README.md", "LICENSE", ".gitignore", "src/app.py", "tests/test_app.py"],
            files={"src/app.py": "print('hi')\n"},
        ))
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["score"], 0)
        self.assertEqual(r["fault_count"], 0)

    def test_missing_basics_are_reported(self):
        r = build_report(snap(paths=["app.py"]))
        self.assertTrue({"no_readme", "no_license", "no_gitignore", "no_tests"} <= ids(r))

    def test_committed_env_is_high_but_env_example_is_not(self):
        bad = build_report(snap(paths=[".env", "README.md"]))
        self.assertIn("committed_env", ids(bad))
        self.assertEqual(next(f for f in bad["findings"] if f["id"] == "committed_env")["severity"], "high")
        ok = build_report(snap(paths=[".env.example", "README.md"]))
        self.assertNotIn("committed_env", ids(ok))

    def test_committed_private_key_is_flagged(self):
        r = build_report(snap(paths=["deploy/server.pem", "README.md"]))
        self.assertIn("committed_keys", ids(r))

    def test_test_fixture_keys_are_low_not_high(self):
        r = build_report(snap(paths=["tests/certs/ca.key", "README.md"]))
        self.assertIn("fixture_keys", ids(r))
        self.assertNotIn("committed_keys", ids(r))

    def test_dependency_folder_is_flagged(self):
        r = build_report(snap(paths=["node_modules/left-pad/index.js", "README.md"]))
        self.assertIn("deps_committed", ids(r))

    def test_node_lockfile_required_when_package_json_exists(self):
        r = build_report(snap(paths=["package.json", "README.md"]))
        self.assertIn("no_lockfile", ids(r))
        r2 = build_report(snap(paths=["package.json", "package-lock.json", "README.md"]))
        self.assertNotIn("no_lockfile", ids(r2))

    def test_test_folder_counts_as_tests(self):
        r = build_report(snap(paths=["README.md", "__tests__/app.spec.js"]))
        self.assertNotIn("no_tests", ids(r))

    def test_archived_and_no_description(self):
        r = build_report(snap(paths=["README.md"], meta={"archived": True, "description": ""}))
        self.assertTrue({"archived", "no_description"} <= ids(r))


class ContentChecks(unittest.TestCase):
    def test_aws_key_is_found_and_redacted(self):
        key = "AKIA" + "ABCDEFGHIJKLMNOP"
        r = build_report(snap(paths=["README.md"], files={"config.py": f"KEY = '{key}'\n"}))
        found = [f for f in r["findings"] if f["title"] == "Secret found: AWS access key ID"]
        self.assertEqual(len(found), 1)
        self.assertNotIn(key, found[0]["evidence"])
        self.assertIn("config.py:1", found[0]["evidence"])

    def test_placeholder_secret_is_ignored(self):
        r = build_report(snap(paths=["README.md"], files={"settings.py": "api_key = 'your_api_key_here_123'\n"}))
        self.assertFalse(any(f["id"] == "secret" for f in r["findings"]))

    def test_real_looking_generic_secret_is_found(self):
        r = build_report(snap(paths=["README.md"], files={"settings.py": "password = 'hunter2hunter2hunter2'\n"}))
        self.assertTrue(any(f["id"] == "secret" for f in r["findings"]))

    def test_python_dangerous_patterns(self):
        code = "import subprocess, yaml, requests\n" \
               "subprocess.run(cmd, shell=True)\n" \
               "data = yaml.load(stream)\n" \
               "safe = yaml.load(stream, Loader=yaml.SafeLoader)\n" \
               "requests.get(url, verify=False)\n" \
               "eval(user_input)\n"
        r = build_report(snap(paths=["README.md"], files={"app.py": code}))
        self.assertTrue({"py_shell_true", "yaml_unsafe", "tls_verify_off", "py_eval"} <= ids(r))
        yaml_f = next(f for f in r["findings"] if f["id"] == "yaml_unsafe")
        self.assertIn("app.py:3", yaml_f["evidence"])  # the safe call on line 4 is not counted

    def test_sql_string_formatting(self):
        r = build_report(snap(paths=["README.md"], files={"db.py": 'q = f"SELECT * FROM users WHERE id = {uid}"\n'}))
        self.assertIn("sql_format", ids(r))

    def test_findings_are_not_duplicated_per_line(self):
        code = "eval(a)\neval(b)\neval(c)\n"
        r = build_report(snap(paths=["README.md"], files={"x.py": code}))
        py_eval = [f for f in r["findings"] if f["id"] == "py_eval"]
        self.assertEqual(len(py_eval), 1)
        self.assertIn("(+2 more)", py_eval[0]["evidence"])

    def test_todo_pile_threshold(self):
        code = "# TODO a\n# TODO b\n# FIXME c\n# TODO d\n# TODO e\n"
        r = build_report(snap(paths=["README.md"], files={"x.py": code}))
        self.assertIn("todo_pile", ids(r))


class ScoringAndText(unittest.TestCase):
    def test_score_caps_at_100(self):
        files = {f"f{i}.py": "eval(x)\nos.system('ls')\n" for i in range(20)}
        r = build_report(snap(paths=[], files=files))
        self.assertLessEqual(r["score"], 100)

    def test_roast_uses_the_worst_finding_first(self):
        r = build_report(snap(paths=[".env", "README.md"]))
        self.assertIn("secrets now belong to the internet", r["roast"])

    def test_redact_never_returns_the_full_value(self):
        self.assertEqual(redact("abcd"), "****")
        self.assertNotIn("supersecretvalue", redact("supersecretvalue"))


class PhpRules(unittest.TestCase):
    def ids(self, code):
        from checks import content_findings
        return {f["id"] for f in content_findings({"page.php": code})}

    def test_dangerous_php_is_found(self):
        code = (
            "<?php\n"
            "$q = \"SELECT name FROM users WHERE id = '$id'\";\n"
            "echo 'Hi ' . $_GET['name'];\n"
            "include($_GET['page']);\n"
            "system('ping ' . $host);\n"
            "$o = unserialize($_COOKIE['o']);\n"
            "eval($code);\n"
        )
        self.assertEqual(
            self.ids(code),
            {"php_sqli", "php_xss", "php_include", "php_command_exec", "php_unserialize", "php_eval"},
        )

    def test_safe_php_is_left_alone(self):
        code = (
            "<?php\n"
            "$stmt = $db->prepare('SELECT * FROM users WHERE id = ?');\n"
            "$res = $db->query(\"SELECT * FROM t\") or die($db->error);\n"
            "echo htmlspecialchars($name);\n"
        )
        self.assertEqual(self.ids(code), set())

    def test_php_findings_map_to_attacks_and_categories(self):
        from checks import content_findings
        from attacks import analyze
        findings = content_findings({"page.php": "<?php\ninclude($_GET['p']);\n"})
        result = analyze(findings, "repo")
        self.assertEqual(result["attacks"][0]["id"], "file_inclusion")
        self.assertEqual({c["key"]: c["count"] for c in result["categories"]}["code"], 1)


if __name__ == "__main__":
    unittest.main()
