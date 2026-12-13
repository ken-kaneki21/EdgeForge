"""Tests for AC power status interpretation."""

import unittest

from edgeforge.power import interpret_power_status


class TestPower(unittest.TestCase):

    def test_connected(self):
        result = interpret_power_status(1, 100)
        self.assertIs(result["ac_connected"], True)
        self.assertEqual(result["battery_percent"], 100)

    def test_disconnected(self):
        result = interpret_power_status(0, 80)
        self.assertIs(result["ac_connected"], False)

    def test_unknown_power(self):
        result = interpret_power_status(255, 80)
        self.assertIsNone(result["ac_connected"])

    def test_unknown_battery(self):
        result = interpret_power_status(1, 255)
        self.assertIsNone(result["battery_percent"])


if __name__ == "__main__":
    unittest.main()
