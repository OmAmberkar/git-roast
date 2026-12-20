"""Offline tests for the bring-your-own-key AI providers. No real key or network call is used."""

import unittest
from unittest import mock

import ai
from ai import AIError, detect_provider, call_ai


class FakeResponse:
    def __init__(self, status_code, body=None):
        self.status_code = status_code
        self._body = body or {}

    def json(self):
        return self._body


def openai_body(text):
    return {"choices": [{"message": {"content": text}}]}


class DetectProviderTests(unittest.TestCase):
    def test_recognises_known_prefixes(self):
        cases = {
            "AIza" + "A" * 35: "gemini",
            "sk-ant-api03-" + "x" * 40: "anthropic",
            "sk-or-v1-" + "x" * 40: "openrouter",
            "sk-proj-" + "x" * 60: "openai",
            "sk-" + "x" * 40: "openai",
            "gsk_" + "x" * 40: "groq",
            "xai-" + "x" * 40: "xai",
        }
        for key, expected in cases.items():
            with self.subTest(key=key[:12]):
                self.assertEqual(detect_provider(key), expected)

    def test_unknown_prefix_returns_none(self):
        # Mistral and DeepSeek keys have no fixed prefix, so the user must pick them.
        self.assertIsNone(detect_provider("abcdefghijklmnopqrstuvwxyz123456"))

    def test_every_provider_has_an_endpoint_and_models(self):
        for provider in ai.PROVIDERS.values():
            self.assertTrue(provider.url.startswith("https://"), provider.id)
            self.assertTrue(ai.models_for(provider), provider.id)


class CallAiTests(unittest.TestCase):
    VERDICT = '{"roast": "Ouch.", "score": 77, "suggestions": ["a"], "standards": ["b"]}'

    def test_openai_format_sends_bearer_and_reads_choices(self):
        with mock.patch("ai.requests.post", return_value=FakeResponse(200, openai_body(self.VERDICT))) as post:
            result = call_ai("openrouter", "sk-or-v1-" + "x" * 30, "prompt")
        self.assertEqual(result["score"], 77)
        url = post.call_args.args[0]
        headers = post.call_args.kwargs["headers"]
        self.assertEqual(url, "https://openrouter.ai/api/v1/chat/completions")
        self.assertTrue(headers["Authorization"].startswith("Bearer sk-or-v1-"))

    def test_anthropic_format_uses_x_api_key_and_reads_content_blocks(self):
        body = {"content": [{"type": "text", "text": self.VERDICT}]}
        with mock.patch("ai.requests.post", return_value=FakeResponse(200, body)) as post:
            result = call_ai("anthropic", "sk-ant-" + "x" * 30, "prompt")
        self.assertEqual(result["roast"], "Ouch.")
        headers = post.call_args.kwargs["headers"]
        self.assertIn("x-api-key", headers)
        self.assertIn("anthropic-version", headers)

    def test_gemini_format_reads_candidates(self):
        body = {"candidates": [{"content": {"parts": [{"text": self.VERDICT}]}}]}
        with mock.patch("ai.requests.post", return_value=FakeResponse(200, body)):
            result = call_ai("gemini", "AIza" + "x" * 35, "prompt")
        self.assertEqual(result["score"], 77)

    def test_rejected_key_stops_at_once(self):
        with mock.patch("ai.requests.post", return_value=FakeResponse(401)) as post:
            with self.assertRaises(AIError) as ctx:
                call_ai("openai", "sk-" + "x" * 30, "prompt")
        self.assertEqual(ctx.exception.code, "AI_KEY_REJECTED")
        self.assertEqual(post.call_count, 1)

    def test_gemini_400_counts_as_bad_key(self):
        with mock.patch("ai.requests.post", return_value=FakeResponse(400)):
            with self.assertRaises(AIError) as ctx:
                call_ai("gemini", "AIza" + "x" * 35, "prompt")
        self.assertEqual(ctx.exception.code, "AI_KEY_REJECTED")

    def test_server_failures_across_all_models_give_unavailable(self):
        with mock.patch("ai.requests.post", return_value=FakeResponse(500)) as post:
            with self.assertRaises(AIError) as ctx:
                call_ai("openai", "sk-" + "x" * 30, "prompt")
        self.assertEqual(ctx.exception.code, "AI_UNAVAILABLE")
        self.assertEqual(post.call_count, len(ai.models_for(ai.PROVIDERS["openai"])))

    def test_unreadable_answer_gives_unavailable(self):
        with mock.patch("ai.requests.post", return_value=FakeResponse(200, {"unexpected": True})):
            with self.assertRaises(AIError) as ctx:
                call_ai("openai", "sk-" + "x" * 30, "prompt")
        self.assertEqual(ctx.exception.code, "AI_UNAVAILABLE")

    def test_models_can_be_overridden_per_provider(self):
        with mock.patch.dict("os.environ", {"OPENAI_MODELS": "only-this-one"}):
            self.assertEqual(ai.models_for(ai.PROVIDERS["openai"]), ["only-this-one"])


if __name__ == "__main__":
    unittest.main()
