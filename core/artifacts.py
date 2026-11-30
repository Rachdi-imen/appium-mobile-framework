"""Failure diagnostics: screenshots and screen recordings for Allure."""

import base64
import logging
import re

import allure
from appium import webdriver

from config.settings import Settings
from core.triage import Diagnosis, format_diagnosis

LOGGER = logging.getLogger(__name__)

# lines that show an app crash or a freeze
CRASH_SIGNALS = re.compile(r"FATAL EXCEPTION|ANR in|AndroidRuntime")


def start_video(driver: webdriver.Remote, settings: Settings) -> bool:
    """Start recording the screen. Returns False if the device cannot record."""
    try:
        driver.start_recording_screen(timeLimit=str(settings.video_time_limit_seconds))
    except Exception:
        LOGGER.warning("Screen recording is unavailable", exc_info=True)
        return False
    LOGGER.info("Screen recording started")
    return True


def stop_video(driver: webdriver.Remote) -> bytes | None:
    """Stop recording and return the video bytes (None if nothing was captured)."""
    try:
        encoded = driver.stop_recording_screen()
    except Exception:
        LOGGER.warning("Could not stop screen recording", exc_info=True)
        return None
    if not encoded:
        LOGGER.warning("Screen recording returned no data")
        return None
    LOGGER.info("Screen recording captured (%d base64 characters)", len(encoded))
    return base64.b64decode(encoded)


def attach_screenshot(driver: webdriver.Remote, name: str) -> None:
    """Attach the current screen to the Allure report."""
    try:
        allure.attach(
            driver.get_screenshot_as_png(),
            name=name,
            attachment_type=allure.attachment_type.PNG,
        )
    except Exception:
        LOGGER.warning("Could not capture a screenshot", exc_info=True)


def attach_page_source(driver: webdriver.Remote, name: str = "page-source") -> None:
    """Attach the UI tree of the current screen to the Allure report."""
    try:
        allure.attach(
            driver.page_source,
            name=name,
            attachment_type=allure.attachment_type.XML,
        )
    except Exception:
        LOGGER.warning("Could not read the page source", exc_info=True)


def relevant_log_lines(
    lines: list[str], package: str, max_lines: int = 100
) -> list[str]:
    """Keep the lines about the app or a crash, drop the system noise."""
    kept = [line for line in lines if package in line or CRASH_SIGNALS.search(line)]
    return kept[-max_lines:]


def attach_logcat(
    driver: webdriver.Remote, package: str, max_lines: int = 200
) -> list[str]:
    """Attach the end of the Android log and the lines about the app."""
    try:
        entries = driver.get_log("logcat")
    except Exception:
        LOGGER.warning("Could not read the logcat", exc_info=True)
        return []
    # the level given by Appium is always 'ALL', the real one is inside the message
    lines = [entry["message"] for entry in entries]
    allure.attach(
        "\n".join(lines[-max_lines:]),
        name="logcat-tail",
        attachment_type=allure.attachment_type.TEXT,
    )
    app_lines = relevant_log_lines(lines, package)
    if app_lines:
        allure.attach(
            "\n".join(app_lines),
            name="logcat-app",
            attachment_type=allure.attachment_type.TEXT,
        )
    return lines


def attach_video(video: bytes, name: str) -> None:
    """Attach a recorded video to the Allure report."""
    allure.attach(video, name=name, attachment_type=allure.attachment_type.MP4)
    LOGGER.info("Video attached to Allure (%d bytes)", len(video))


def attach_diagnosis(diagnosis: Diagnosis) -> None:
    """Attach the failure diagnosis to the Allure report."""
    allure.attach(
        format_diagnosis(diagnosis),
        name="failure-diagnosis",
        attachment_type=allure.attachment_type.TEXT,
    )
