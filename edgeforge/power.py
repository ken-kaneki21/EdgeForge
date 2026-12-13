"""Read-only Windows AC power status."""

import ctypes
import platform

from ctypes import wintypes


class SystemPowerStatus(ctypes.Structure):

    _fields_ = [
        ("ACLineStatus", wintypes.BYTE),
        ("BatteryFlag", wintypes.BYTE),
        ("BatteryLifePercent", wintypes.BYTE),
        ("SystemStatusFlag", wintypes.BYTE),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]


def interpret_power_status(ac_status, battery_percent):

    return {
        "ac_connected": {
            0: False,
            1: True,
        }.get(ac_status),
        "battery_percent": (
            battery_percent
            if 0 <= battery_percent <= 100
            else None
        ),
    }


def read_power_status():

    if platform.system() != "Windows":
        return {
            "status": "unsupported_platform",
            "ac_connected": None,
            "battery_percent": None,
        }

    status = SystemPowerStatus()

    function = ctypes.WinDLL(
        "kernel32",
        use_last_error=True,
    ).GetSystemPowerStatus

    function.argtypes = [
        ctypes.POINTER(SystemPowerStatus)
    ]

    function.restype = wintypes.BOOL

    success = function(ctypes.byref(status))

    if not success:
        return {
            "status": "api_error",
            "ac_connected": None,
            "battery_percent": None,
        }

    return {
        "status": "ok",
        **interpret_power_status(
            status.ACLineStatus,
            status.BatteryLifePercent,
        ),
    }
