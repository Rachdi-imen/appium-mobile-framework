"""Shared Pytest fixtures: configuration, driver lifecycle and failure artifacts."""

from collections.abc import Generator, Iterator

import pytest
from appium import webdriver

from config.settings import Settings, get_settings
from core.artifacts import (
    attach_diagnosis,
    attach_logcat,
    attach_page_source,
    attach_screenshot,
    attach_video,
    start_video,
    stop_video,
)
from core.driver_factory import create_driver
from core.triage import triage
from pages.cart_page import CartPage
from pages.catalog_page import CatalogPage
from pages.login_page import LoginPage
from pages.product_page import ProductPage

# we save the result of each test step here, to know if the test failed
PHASE_REPORTS: pytest.StashKey[dict[str, pytest.TestReport]] = pytest.StashKey()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    """Remember each phase result so fixtures can tell whether the test failed."""
    report = yield
    item.stash.setdefault(PHASE_REPORTS, {})[report.when] = report
    return report


def _test_failed(item: pytest.Item) -> bool:
    return any(rep.failed for rep in item.stash.get(PHASE_REPORTS, {}).values())


def _failure_text(item: pytest.Item) -> str:
    """The error text that pytest wrote for the failed phases of the test."""
    reports = item.stash.get(PHASE_REPORTS, {})
    return "\n".join(rep.longreprtext for rep in reports.values() if rep.failed)


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Validated configuration, loaded once per Pytest process."""
    return get_settings()


@pytest.fixture
def driver(
    settings: Settings, request: pytest.FixtureRequest
) -> Iterator[webdriver.Remote]:
    """Fresh Appium session per test. Keeps evidence files on failure."""
    package = settings.android_app_package
    try:
        session = create_driver(settings, session_name=request.node.name)
    except Exception as exc:
        # no session means no screenshot, but the error text is still useful
        attach_diagnosis(triage(str(exc), package=package))
        raise
    recording = start_video(session, settings) if settings.record_video else False
    try:
        yield session
    finally:
        failed = _test_failed(request.node)
        if failed:
            attach_screenshot(session, "failure-screenshot")
            attach_page_source(session)
            log_lines = attach_logcat(session, package)
            diagnosis = triage(_failure_text(request.node), log_lines, package)
            attach_diagnosis(diagnosis)
        video = stop_video(session) if recording else None
        if failed and video:
            attach_video(video, "failure-video")
        session.quit()


@pytest.fixture
def login_page(driver: webdriver.Remote) -> LoginPage:
    """Open the login screen with one product in the cart."""
    catalog = CatalogPage(driver)
    assert catalog.is_loaded()
    catalog.open_product("Sauce Labs Backpack")

    product = ProductPage(driver)
    assert product.is_loaded()
    product.add_to_cart()
    product.open_cart()

    cart = CartPage(driver)
    assert cart.is_loaded()
    cart.proceed_to_checkout()

    login = LoginPage(driver)
    assert login.is_loaded()
    return login
