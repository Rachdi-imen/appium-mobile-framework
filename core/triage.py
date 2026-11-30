"""Rule-based failure triage: put a failure in a category, no AI model needed."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum


class Category(StrEnum):
    APP_CRASH = "app-crash"
    ENVIRONMENT = "environment"
    APP_START = "app-start"
    SESSION = "session"
    ELEMENT_NOT_FOUND = "element-not-found"
    SCREEN_NOT_LOADED = "screen-not-loaded"
    ASSERTION = "assertion"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Diagnosis:
    category: Category
    summary: str
    hint: str
    # the text that made the rule match
    evidence: str = ""


# the order matters: the first rule that matches wins
RULES: list[tuple[Category, re.Pattern[str], str, str]] = [
    (
        Category.ENVIRONMENT,
        re.compile(r"Error getting device API level|adbExec|adb.*timed out"),
        "The device or adb did not answer in time.",
        "Restart adb and the emulator, then run the test again. Not an app bug.",
    ),
    (
        Category.APP_START,
        re.compile(r"never started|Cannot start the"),
        "The app did not start.",
        "Check that the app is installed and that its start activity is correct.",
    ),
    (
        Category.SESSION,
        re.compile(r"InvalidSessionId|session is either terminated or not started"),
        "The Appium session was lost.",
        "Look at the Appium server log: it may have been restarted or crashed.",
    ),
    (
        Category.ELEMENT_NOT_FOUND,
        re.compile(
            r"Element not (?:visible|clickable)|No element found"
            r"|Not found after \d+ swipes|Product not found|NoSuchElement"
        ),
        "An element was not found on the screen.",
        "Compare the locator with the page-source attachment: it may have changed.",
    ),
    (
        Category.SCREEN_NOT_LOADED,
        # pytest explains a failed 'assert page.is_loaded()' like this
        re.compile(r"where False = .*is_loaded"),
        "The expected screen did not open.",
        "Look at the screenshot to see which screen the app is really on.",
    ),
    (
        Category.ASSERTION,
        re.compile(r"AssertionError"),
        "A check in the test is false.",
        "Compare the expected and the real value in the error message.",
    ),
]


def _crash_evidence(log_lines: Sequence[str], package: str) -> str:
    """Return the log line that shows a crash or a freeze of the app, if any."""
    if not package:
        return ""
    for line in log_lines:
        # Android writes 'Process: <package>' in a crash and 'ANR in <package>' in a freeze
        if f"Process: {package}" in line or f"ANR in {package}" in line:
            return line.strip()
    return ""


def triage(
    error_text: str, log_lines: Sequence[str] = (), package: str = ""
) -> Diagnosis:
    """Give a category to a failure, from its error text and the Android log."""
    # a crash explains everything else, so we look for it first
    crash = _crash_evidence(log_lines, package)
    if crash:
        return Diagnosis(
            Category.APP_CRASH,
            "The app crashed or froze during the test.",
            "Open the logcat-app attachment to see the stack trace.",
            crash[:200],
        )
    for category, pattern, summary, hint in RULES:
        match = pattern.search(error_text)
        if match:
            return Diagnosis(category, summary, hint, match.group(0)[:200])
    return Diagnosis(
        Category.UNKNOWN,
        "No rule matches this failure.",
        "Read the error message and the screenshot by hand.",
    )


def format_diagnosis(diagnosis: Diagnosis) -> str:
    """Write the diagnosis as plain text for the report."""
    lines = [
        f"Category: {diagnosis.category}",
        f"Summary: {diagnosis.summary}",
        f"Next step: {diagnosis.hint}",
    ]
    if diagnosis.evidence:
        lines.append(f"Matched text: {diagnosis.evidence}")
    return "\n".join(lines)
