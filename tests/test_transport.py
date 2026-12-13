"""Tests for bounded local streaming transport."""

import io
import json
import unittest

from unittest.mock import patch, Mock

from edgeforge.streaming import StreamProtocolError
from edgeforge.transport import (
    StreamingTransport,
    TransportCancelled,
    TransportError,
    TransportTimeout,
    build_payload,
)


def final_record():
    return {
        "done": True,
        "response": "",
        "done_reason": "stop",
        "total_duration": 2000000000,
        "load_duration": 100000000,
        "prompt_eval_count": 20,
        "prompt_eval_duration": 200000000,
        "eval_count": 15,
        "eval_duration": 1500000000,
    }


def encode_records(records):
    return b"".join(
        json.dumps(record).encode("utf-8") + b"\n"
        for record in records
    )


class FakeResponse(io.BytesIO):

    def __init__(self, records, status=200):
        super().__init__(encode_records(records))
        self.status = status


class TestTransport(unittest.TestCase):

    def setUp(self):
        self.transport = StreamingTransport()

        self.connection = Mock()

        self.patcher = patch(
            "edgeforge.transport.http.client.HTTPConnection",
            return_value=self.connection,
        )

        self.constructor = self.patcher.start()

        self.addCleanup(self.patcher.stop)

    def set_response(self, records, status=200):
        response = FakeResponse(records, status)
        self.connection.getresponse.return_value = response
        return response

    def generate(self, **kwargs):
        return self.transport.generate(
            "test:latest",
            "Test prompt",
            **kwargs,
        )

    def test_payload(self):
        payload = build_payload("test", "hello", 64)

        self.assertTrue(payload["stream"])
        self.assertFalse(payload["think"])
        self.assertEqual(payload["keep_alive"], "30m")
        self.assertEqual(payload["options"]["num_ctx"], 2048)
        self.assertEqual(payload["options"]["num_predict"], 64)

    def test_valid_stream(self):
        response = self.set_response([
            {"done": False, "response": "Hello"},
            {"done": False, "response": " world"},
            final_record(),
        ])

        events = []

        result = self.generate(on_event=events.append)

        self.assertTrue(result["completed"])
        self.assertEqual(result["eval_count"], 15)
        self.assertEqual(result["chunk_count"], 3)
        self.assertEqual(len(events), 3)

        self.assertEqual(
            events[0]["raw_record"]["response"],
            "Hello",
        )

        self.assertTrue(response.closed)
        self.connection.close.assert_called_once()

    def test_loopback_destination(self):
        self.set_response([final_record()])

        self.generate()

        self.constructor.assert_called_once_with(
            "127.0.0.1",
            port=11434,
            timeout=30.0,
        )

        args = self.connection.request.call_args.args

        self.assertEqual(args[0], "POST")
        self.assertEqual(args[1], "/api/generate")

    def test_http_error(self):
        response = self.set_response([], status=500)

        with self.assertRaises(TransportError):
            self.generate()

        self.assertTrue(response.closed)
        self.connection.close.assert_called_once()

    def test_redirect_rejected(self):
        self.set_response([], status=302)

        with self.assertRaises(TransportError):
            self.generate()

    def test_incomplete_stream(self):
        self.set_response([
            {"done": False, "response": "Partial"}
        ])

        with self.assertRaises(StreamProtocolError):
            self.generate()

        self.connection.close.assert_called_once()

    def test_cancel_before_request(self):
        with self.assertRaises(TransportCancelled):
            self.generate(
                should_cancel=lambda: True
            )

        self.connection.request.assert_not_called()
        self.connection.close.assert_called_once()

    def test_cancel_after_event(self):
        response = self.set_response([
            {"done": False, "response": "Hello"},
            final_record(),
        ])

        events = []

        with self.assertRaises(TransportCancelled):
            self.generate(
                on_event=events.append,
                should_cancel=lambda: bool(events),
            )

        self.assertEqual(len(events), 1)
        self.assertTrue(response.closed)
        self.connection.close.assert_called_once()

    def test_timeout(self):
        self.connection.getresponse.side_effect = (
            TimeoutError()
        )

        with self.assertRaises(TransportTimeout):
            self.generate()

        self.connection.close.assert_called_once()

    def test_connection_failure(self):
        self.connection.request.side_effect = (
            ConnectionRefusedError()
        )

        with self.assertRaises(TransportError):
            self.generate()

        self.connection.close.assert_called_once()

    def test_byte_budget(self):
        self.set_response([final_record()])

        with patch(
            "edgeforge.transport.MAX_STREAM_BYTES", 10
        ):
            with self.assertRaises(StreamProtocolError):
                self.generate()

    def test_event_budget(self):
        self.set_response([
            {"done": False, "response": "A"},
            final_record(),
        ])

        with patch(
            "edgeforge.transport.MAX_STREAM_EVENTS", 1
        ):
            with self.assertRaises(StreamProtocolError):
                self.generate()

    def test_callback_failure_cleanup(self):
        response = self.set_response([final_record()])

        def failing_callback(event):
            raise RuntimeError("Evidence write failed")

        with self.assertRaises(RuntimeError):
            self.generate(on_event=failing_callback)

        self.assertTrue(response.closed)
        self.connection.close.assert_called_once()

    def test_invalid_prompt(self):
        with self.assertRaises(ValueError):
            build_payload("test", "")

    def test_prompt_size_limit(self):
        with self.assertRaises(ValueError):
            build_payload("test", "x" * 65537)

    def test_invalid_timeout(self):
        with self.assertRaises(ValueError):
            StreamingTransport(
                socket_timeout=float("nan")
            )


if __name__ == "__main__":
    unittest.main()
