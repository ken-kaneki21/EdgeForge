"""Tests for the local Ollama API adapter."""

import io
import json
import unittest
import urllib.error

from unittest.mock import patch

from edgeforge.ollama import (
    OllamaClient,
    OllamaConnectionError,
    OllamaTimeoutError,
    OllamaHTTPError,
    OllamaProtocolError,
)


class TestOllama(unittest.TestCase):

    def setUp(self):
        self.client = OllamaClient(timeout=5)

    def response(self, payload):
        return io.BytesIO(json.dumps(payload).encode("utf-8"))

    def test_version(self):
        with patch.object(
            self.client.opener, "open",
            return_value=self.response({"version": "test-version"}),
        ):
            self.assertEqual(self.client.version(), "test-version")

    def test_model_list(self):
        models = [{"name": "test:latest"}]

        with patch.object(
            self.client.opener, "open",
            return_value=self.response({"models": models}),
        ):
            self.assertEqual(self.client.list_models(), models)

    def test_generate_payload(self):
        payload = {
            "done": True,
            "response": "Hello",
            "eval_count": 1,
            "eval_duration": 100000000,
        }

        with patch.object(
            self.client.opener, "open",
            return_value=self.response(payload),
        ) as mocked:
            result = self.client.generate(
                "test:latest", "Say hello", 64
            )

        request = mocked.call_args.args[0]
        body = json.loads(request.data)

        self.assertEqual(result, payload)
        self.assertEqual(
            request.full_url,
            "http://127.0.0.1:11434/api/generate",
        )
        self.assertFalse(body["stream"])
        self.assertFalse(body["think"])
        self.assertEqual(body["keep_alive"], "30m")
        self.assertEqual(body["options"]["num_ctx"], 2048)
        self.assertEqual(body["options"]["num_predict"], 64)

    def test_connection_failure(self):
        with patch.object(
            self.client.opener, "open",
            side_effect=urllib.error.URLError(
                ConnectionRefusedError()
            ),
        ):
            with self.assertRaises(OllamaConnectionError):
                self.client.version()

    def test_timeout(self):
        with patch.object(
            self.client.opener, "open",
            side_effect=TimeoutError(),
        ):
            with self.assertRaises(OllamaTimeoutError):
                self.client.version()

    def test_http_error(self):
        error = urllib.error.HTTPError(
            self.client.BASE_URL, 500,
            "Server error", {}, io.BytesIO(b"error")
        )

        with patch.object(
            self.client.opener, "open", side_effect=error
        ):
            with self.assertRaises(OllamaHTTPError):
                self.client.version()

    def test_invalid_json(self):
        with patch.object(
            self.client.opener, "open",
            return_value=io.BytesIO(b"invalid JSON"),
        ):
            with self.assertRaises(OllamaProtocolError):
                self.client.version()

    def test_missing_version(self):
        with patch.object(
            self.client.opener, "open",
            return_value=self.response({}),
        ):
            with self.assertRaises(OllamaProtocolError):
                self.client.version()

    def test_incomplete_generation(self):
        with patch.object(
            self.client.opener, "open",
            return_value=self.response({"done": False}),
        ):
            with self.assertRaises(OllamaProtocolError):
                self.client.generate("test", "hello")

    def test_invalid_generation_budget(self):
        with self.assertRaises(ValueError):
            self.client.generate("test", "hello", 0)

    def test_response_size_limit(self):
        self.client.MAX_RESPONSE_BYTES = 10

        with patch.object(
            self.client.opener, "open",
            return_value=io.BytesIO(b"x" * 11),
        ):
            with self.assertRaises(OllamaProtocolError):
                self.client.version()


if __name__ == "__main__":
    unittest.main()
