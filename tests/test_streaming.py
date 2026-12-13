"""Regression tests for streaming inference records."""

import json
import unittest

from edgeforge.streaming import (
    MAX_LINE_BYTES,
    StreamAccumulator,
    StreamProtocolError,
    parse_stream_line,
    validate_final_metrics,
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


class TestStreaming(unittest.TestCase):

    def test_valid_line(self):
        record = parse_stream_line(
            b'{"done":false,"response":"Hello"}'
        )

        self.assertEqual(record["response"], "Hello")
        self.assertFalse(record["done"])

    def test_invalid_json(self):
        with self.assertRaises(StreamProtocolError):
            parse_stream_line(b"invalid JSON")

    def test_invalid_utf8(self):
        with self.assertRaises(StreamProtocolError):
            parse_stream_line(b"\xff")

    def test_non_object(self):
        with self.assertRaises(StreamProtocolError):
            parse_stream_line(b"[]")

    def test_oversized_line(self):
        with self.assertRaises(StreamProtocolError):
            parse_stream_line(b"x" * (MAX_LINE_BYTES + 1))

    def test_runtime_error(self):
        with self.assertRaises(StreamProtocolError):
            parse_stream_line(b'{"error":"test error"}')

    def test_invalid_done_flag(self):
        with self.assertRaises(StreamProtocolError):
            parse_stream_line(b'{"done":"true"}')

    def test_invalid_response(self):
        with self.assertRaises(StreamProtocolError):
            parse_stream_line(
                b'{"done":false,"response":123}'
            )

    def test_valid_metrics(self):
        metrics = validate_final_metrics(final_record())

        self.assertEqual(
            metrics["decode_tokens_per_second"], 10
        )

        self.assertEqual(
            metrics["prefill_tokens_per_second"], 100
        )

    def test_missing_metric(self):
        record = final_record()
        del record["eval_duration"]

        with self.assertRaises(StreamProtocolError):
            validate_final_metrics(record)

    def test_negative_metric(self):
        record = final_record()
        record["eval_count"] = -1

        with self.assertRaises(StreamProtocolError):
            validate_final_metrics(record)

    def test_zero_decode_duration(self):
        record = final_record()
        record["eval_duration"] = 0

        with self.assertRaises(StreamProtocolError):
            validate_final_metrics(record)

    def test_zero_tokens(self):
        record = final_record()
        record["eval_count"] = 0

        with self.assertRaises(StreamProtocolError):
            validate_final_metrics(record)

    def test_boolean_metric_rejected(self):
        record = final_record()
        record["eval_count"] = True

        with self.assertRaises(StreamProtocolError):
            validate_final_metrics(record)

    def test_incomplete_summary(self):
        accumulator = StreamAccumulator(1000000000)

        with self.assertRaises(StreamProtocolError):
            accumulator.summary()

    def test_chunks_are_not_tokens(self):
        accumulator = StreamAccumulator(1000000000)

        accumulator.add(
            {"done": False, "response": "Hello world"},
            received_ns=1200000000,
        )

        accumulator.add(
            final_record(),
            received_ns=3000000000,
        )

        result = accumulator.summary()

        self.assertEqual(result["chunk_count"], 2)
        self.assertEqual(result["output_chunk_count"], 1)
        self.assertEqual(result["eval_count"], 15)

        self.assertEqual(
            result["first_output_latency_ms"], 200
        )

        self.assertEqual(result["end_to_end_ms"], 2000)

    def test_data_after_completion(self):
        accumulator = StreamAccumulator(1000000000)

        accumulator.add(
            final_record(),
            received_ns=2000000000,
        )

        with self.assertRaises(StreamProtocolError):
            accumulator.add(
                {"done": False, "response": "extra"},
                received_ns=3000000000,
            )

    def test_non_monotonic_timestamp(self):
        accumulator = StreamAccumulator(1000000000)

        with self.assertRaises(StreamProtocolError):
            accumulator.add(
                {"done": False, "response": "test"},
                received_ns=999999999,
            )

    def test_thinking_not_first_output(self):
        accumulator = StreamAccumulator(1000000000)

        accumulator.add(
            {
                "done": False,
                "thinking": "internal text",
                "response": "",
            },
            received_ns=1100000000,
        )

        self.assertIsNone(accumulator.first_output_ns)

        accumulator.add(
            {"done": False, "response": "Answer"},
            received_ns=1300000000,
        )

        accumulator.add(
            final_record(),
            received_ns=3000000000,
        )

        self.assertEqual(
            accumulator.summary()["first_output_latency_ms"],
            300,
        )

    def test_final_line_can_contain_output(self):
        accumulator = StreamAccumulator(1000000000)

        record = final_record()
        record["response"] = "Final answer"

        accumulator.add(
            record,
            received_ns=2000000000,
        )

        self.assertEqual(
            accumulator.summary()["output_chunk_count"],
            1,
        )


if __name__ == "__main__":
    unittest.main()
