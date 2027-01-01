"""Exercise provider wire protocols with synthetic credentials and no external network."""

import json
import os
import unittest
from unittest.mock import patch

from askmirror.classifier import Decision, check_model, classify
from askmirror.providers import ModelError, Settings


def response(content):
    return {
        "status": "completed",
        "error": None,
        "output": [{"type": "message", "content": [{"type": "output_text", "text": content}]}],
    }


def message(content):
    return {
        "stop_reason": "end_turn",
        "content": [{"type": "thinking"}, {"type": "text", "text": content}],
    }


def completion(content):
    return {"choices": [{"finish_reason": "stop", "message": {"content": content}}]}


class ProviderTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "test-openai",
                "ANTHROPIC_API_KEY": "test-anthropic",
                "ASKMIRROR_API_KEY": "test-compatible",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        connection = patch("askmirror.providers.HTTPSConnection")
        self.https = connection.start()
        self.addCleanup(connection.stop)
        self.client = self.https.return_value
        self.reply = self.client.getresponse.return_value
        self.reply.status = 200

    def respond(self, wrap, intent):
        self.reply.read.return_value = json.dumps(wrap(json.dumps({"intent": intent}))).encode()

    def request(self, index=0):
        method, path, data, headers = self.client.request.call_args_list[index].args
        self.assertEqual(method, "POST")
        return path, json.loads(data), headers

    def test_responses_single_call_private_by_default(self):
        settings = Settings(provider="openai")
        check_model(settings)
        self.https.assert_not_called()
        self.respond(response, "question")
        decision = classify("explain", settings, {"assistant": "private-context"})
        self.assertEqual(decision, Decision("question"))
        self.assertEqual(self.https.call_count, 1)
        self.assertEqual(self.https.call_args.args[0], "api.openai.com")
        path, body, headers = self.request()
        self.assertEqual(path, "/v1/responses")
        self.assertEqual(headers["Authorization"], "Bearer test-openai")
        self.assertFalse(body["store"])
        spec = body["text"]["format"]
        self.assertEqual(spec["type"], "json_schema")
        self.assertTrue(spec["strict"])
        self.assertEqual(spec["schema"]["required"], ["intent"])
        self.assertIn("explain", body["input"][0]["content"])
        self.assertNotIn("private-context", json.dumps(body))
        self.assertNotIn("test-openai", json.dumps(body))

    def test_check_ins_use_the_same_contract_for_all_api_providers(self):
        for wrap, config in (
            (response, Settings(provider="openai")),
            (message, Settings(provider="anthropic")),
            (
                completion,
                Settings(
                    provider="openai-compatible",
                    model="mock",
                    base_url="https://example.org/v1",
                    response_format="json_schema",
                ),
            ),
        ):
            with self.subTest(provider=config.provider):
                self.client.request.reset_mock()
                self.respond(wrap, "status")
                self.assertEqual(classify("Is it ready?", config), Decision("status"))
                self.assertIn('"status"', json.dumps(self.request(0)[1]))
                self.client.request.assert_called_once()

    def test_other_label_never_triggers_an_additional_api_call(self):
        self.respond(response, "other")
        self.assertEqual(classify("unclear", Settings(provider="openai")), Decision("other"))
        self.client.request.assert_called_once()

    def test_messages_one_call_with_context(self):
        settings = Settings(provider="anthropic", context=True)
        self.respond(message, "correction")
        decision = classify(
            "try again", settings, {"user": "previous-human", "assistant": "previous-ai"}
        )
        self.assertEqual(decision, Decision("correction"))
        self.assertEqual(self.https.call_count, 1)
        self.assertEqual(self.https.call_args.args[0], "api.anthropic.com")
        path, body, headers = self.request()
        self.assertEqual(path, "/v1/messages")
        self.assertEqual(headers["anthropic-version"], "2023-06-01")
        self.assertEqual(headers["x-api-key"], "test-anthropic")
        self.assertNotIn("Authorization", headers)
        self.assertEqual(body["output_config"]["format"]["type"], "json_schema")
        self.assertIn("previous-human", body["messages"][0]["content"])
        self.assertIn("previous-ai", body["messages"][0]["content"])

    def test_compatible_schema_and_dedicated_key(self):
        settings = Settings(
            provider="openai-compatible",
            base_url="https://example.org:443/gateway/v1/",
            model="vendor/model:small",
            response_format="json_schema",
        )
        self.respond(completion, "task")
        self.assertEqual(classify("do it", settings), Decision("task"))
        self.assertEqual(self.https.call_args.args, ("example.org", 443))
        path, body, headers = self.request()
        self.assertEqual(path, "/gateway/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer test-compatible")
        self.assertTrue(body["response_format"]["json_schema"]["strict"])
        self.assertNotIn(b"test-compatible", settings.dump())
        self.assertFalse(settings.context)

    def test_bad_configuration_and_keys_fail_before_request(self):
        for url in [
            "http://example.org",
            "https://example.org/v1?key=x",
            "https://x@y",
            "ftp://localhost",
            "https://example.org/v1/chat/completions",
            "https://h/../v1",
            "https://x:99999",
            "https://x#frag",
        ]:
            with self.subTest(url=url), self.assertRaises(ModelError):
                Settings(provider="openai-compatible", model="m", base_url=url)
        for provider in ("openai", "anthropic", "ollama"):
            with self.assertRaises(ModelError):
                Settings(provider=provider, base_url="https://example.org")
        with self.assertRaises(ModelError):
            Settings(provider="openai", key_env="sk-fake")
        for value in ("", "invalid\nheader"):
            with (
                patch.dict(os.environ, {"OPENAI_API_KEY": value}),
                self.assertRaises(ModelError) as err,
            ):
                classify("private", Settings(provider="openai"))
            self.assertEqual(err.exception.code, "no_key")
        self.https.assert_not_called()

    def test_errors_do_not_leak_response_retry_or_follow_redirects(self):
        for status, code in [
            (401, "auth"),
            (403, "auth"),
            (429, "limited"),
            (307, "rejected"),
            (500, "unavailable"),
            (404, "missing"),
            (400, "rejected"),
            (504, "timeout"),
        ]:
            self.reply.status = status
            self.reply.read.return_value = b"private response"
            with self.subTest(status=status), self.assertRaises(ModelError) as err:
                classify("private prompt", Settings(provider="openai"))
            self.assertEqual(err.exception.code, code)
            self.assertNotIn("private", str(err.exception))
            self.reply.read.assert_not_called()
            self.https.assert_called_once()
            self.client.close.assert_called_once()
            self.https.reset_mock()

    def test_invalid_payloads_and_incomplete_decisions(self):
        first = '{"intent":"task"}'
        for data in (
            b"html text",
            b"[]",
            b"x" * 1_000_001,
            json.dumps(response("not-json")).encode(),
            json.dumps(response('{"intent":"unknown"}')).encode(),
            json.dumps(response("{}")).encode(),
            json.dumps(response('{"intent":"task","act":"a","extra":"b"}')).encode(),
            json.dumps({**response(first), "status": "incomplete"}).encode(),
            json.dumps({**response(first), "error": {"code": "failed"}}).encode(),
            json.dumps(
                {
                    "status": "completed",
                    "output": [{"type": "message", "content": [{"type": "refusal"}]}],
                }
            ).encode(),
        ):
            self.reply.read.return_value = data
            with self.assertRaises(ModelError) as err:
                classify("private", Settings(provider="openai"))
            self.assertEqual(err.exception.code, "invalid")
        self.client.request.reset_mock()
        self.reply.read.side_effect = TimeoutError()
        with self.assertRaises(ModelError) as err:
            classify("private", Settings(provider="openai"))
        self.assertEqual(err.exception.code, "timeout")
        self.client.request.assert_called_once()
