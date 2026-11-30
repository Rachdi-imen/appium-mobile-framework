"""Unit tests for the failure triage (no device needed)."""

import pytest

from core.triage import Category, format_diagnosis, triage

PACKAGE = "com.saucelabs.mydemoapp.android"

# error messages from real failures of this project, shortened
REAL_FAILURES = [
    pytest.param(
        "WebDriverException: Message: Error getting device API level. Original "
        "error: Error executing adbExec. Command 'adb shell getprop' timed out "
        "after 20000ms",
        Category.ENVIRONMENT,
        id="adb-timeout",
    ),
    pytest.param(
        f"WebDriverException: Cannot start the '{PACKAGE}' application. Original "
        f"error: '{PACKAGE}.view.activities.SplashActivity' never started.",
        Category.APP_START,
        id="splash-never-started",
    ),
    pytest.param(
        "InvalidSessionIdException: Message: A session is either terminated or "
        "not started",
        Category.SESSION,
        id="session-lost",
    ),
    pytest.param(
        "TimeoutException: Message: Element not clickable: Saved user "
        "bod@example.com (xpath=//android.widget.TextView)",
        Category.ELEMENT_NOT_FOUND,
        id="element-not-clickable",
    ),
    pytest.param(
        "AssertionError: assert False\n +  where False = is_loaded()\n"
        " +    where is_loaded = <pages.review_page.ReviewPage object>.is_loaded",
        Category.SCREEN_NOT_LOADED,
        id="screen-not-loaded",
    ),
    pytest.param(
        "AssertionError: assert 'Products' == 'Sauce Labs Backpack'",
        Category.ASSERTION,
        id="wrong-value",
    ),
    pytest.param(
        "RuntimeError: something nobody planned for",
        Category.UNKNOWN,
        id="no-rule",
    ),
]


@pytest.mark.parametrize(("error", "expected"), REAL_FAILURES)
def test_real_failures_get_the_right_category(error: str, expected: Category) -> None:
    assert triage(error).category is expected


def test_crash_in_the_log_wins_over_the_error_text() -> None:
    # made-up lines that follow the standard Android crash format
    log = [
        "E AndroidRuntime: FATAL EXCEPTION: main",
        f"E AndroidRuntime: Process: {PACKAGE}, PID: 1234",
    ]
    error = "TimeoutException: Message: Element not visible: Cart button"
    diagnosis = triage(error, log, PACKAGE)
    assert diagnosis.category is Category.APP_CRASH


def test_crash_of_another_app_is_ignored() -> None:
    log = ["E AndroidRuntime: Process: com.other.app, PID: 1234"]
    error = "TimeoutException: Message: Element not visible: Cart button"
    assert triage(error, log, PACKAGE).category is Category.ELEMENT_NOT_FOUND


def test_diagnosis_keeps_the_text_that_matched() -> None:
    diagnosis = triage("TimeoutException: Element not clickable: Login button")
    assert "Element not clickable" in diagnosis.evidence


def test_diagnosis_is_written_for_the_report() -> None:
    text = format_diagnosis(triage("AssertionError: assert 1 == 2"))
    assert text.startswith("Category: assertion")
    assert "Next step:" in text
