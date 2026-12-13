import io
import json
import unittest

from unittest.mock import patch
from edgeforge.transport import StreamingTransport
from edgeforge.streaming import StreamProtocolError


class FakeResponse(io.BytesIO):
    status = 200


def stream(records):
    return FakeResponse(
        b"".join(
            json.dumps(r).encode("utf-8") + b"\n"
            for r in records
        )
    )


def final():
    return {
        "done": True,
        "message": {
            "role": "assistant",
            "content": ""
        },
        "done_reason": "stop",
        "total_duration": 1000000000,
        "load_duration": 0,
        "prompt_eval_count": 20,
        "prompt_eval_duration": 100000000,
        "eval_count": 10,
        "eval_duration": 900000000,
    }


class ChatTransportTests(unittest.TestCase):

    @patch("edgeforge.transport.http.client.HTTPConnection")
    def test_chat_separation(self, connection):

        records = [
            {
                "done": False,
                "message": {
                    "role": "assistant",
                    "thinking": "calculation"
                }
            },
            {
                "done": False,
                "message": {
                    "role": "assistant",
                    "content": "26"
                }
            },
            final()
        ]

        connection.return_value.getresponse.return_value = (
            stream(records)
        )

        events = []

        summary = StreamingTransport().generate(
            "test-model",
            "test prompt",
            think=True,
            endpoint="chat",
            on_event=events.append,
        )

        call = connection.return_value.request.call_args

        self.assertEqual(call.args[1], "/api/chat")

        body = json.loads(call.kwargs["body"])

        self.assertTrue(body["think"])
        self.assertNotIn("prompt", body)

        self.assertEqual(
            body["messages"],
            [{"role": "user", "content": "test prompt"}]
        )

        self.assertEqual(
            events[0]["raw_record"]["thinking"],
            "calculation"
        )

        self.assertEqual(
            events[1]["raw_record"]["response"],
            "26"
        )

        self.assertEqual(
            events[0]["original_chat_record"],
            records[0]
        )

        self.assertEqual(summary["eval_count"], 10)
        self.assertTrue(summary["completed"])


    @patch("edgeforge.transport.http.client.HTTPConnection")
    def test_invalid_chat_message(self, connection):

        for message in (
            None,
            [],
            {"content": 42},
            {"thinking": True},
        ):
            with self.subTest(message=message):

                connection.return_value.getresponse.return_value = (
                    stream([
                        {"done": False, "message": message}
                    ])
                )

                with self.assertRaises(StreamProtocolError):
                    StreamingTransport().generate(
                        "model",
                        "prompt",
                        endpoint="chat"
                    )


    def test_invalid_endpoint(self):

        with self.assertRaises(ValueError):
            StreamingTransport().generate(
                "model",
                "prompt",
                endpoint="external"
            )


if __name__ == "__main__":
    unittest.main()
