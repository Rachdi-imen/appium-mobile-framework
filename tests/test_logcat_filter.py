"""Unit tests for the logcat filter (no device needed)."""

from core.artifacts import relevant_log_lines

PACKAGE = "com.saucelabs.mydemoapp.android"
NOISE = "11-30 11:00:14.071  9137  9502 E ctbc    :  at ctdd.execute(PG:1)"
APP_LINE = f"11-30 11:00:15.000  1234  1234 I ActivityManager: Start proc {PACKAGE}"
CRASH_LINE = "11-30 11:00:16.000  1234  1234 E AndroidRuntime: FATAL EXCEPTION: main"


def test_system_noise_is_dropped() -> None:
    assert relevant_log_lines([NOISE], PACKAGE) == []


def test_app_and_crash_lines_are_kept() -> None:
    lines = [NOISE, APP_LINE, NOISE, CRASH_LINE]
    assert relevant_log_lines(lines, PACKAGE) == [APP_LINE, CRASH_LINE]


def test_only_the_last_lines_are_kept() -> None:
    lines = [APP_LINE] * 10
    assert len(relevant_log_lines(lines, PACKAGE, max_lines=3)) == 3
