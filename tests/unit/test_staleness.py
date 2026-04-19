from datetime import date, timedelta

from yoink.core.staleness import WARN_AFTER_DAYS, check_staleness


def test_no_build_date_no_warning():
    assert check_staleness(None) is None


def test_fresh_build_no_warning():
    today = date.today()
    assert check_staleness(today) is None


def test_stale_build_warns():
    old = date.today() - timedelta(days=WARN_AFTER_DAYS + 1)
    warning = check_staleness(old)
    assert warning is not None
    assert "days ago" in warning


def test_exactly_at_threshold_no_warning():
    borderline = date.today() - timedelta(days=WARN_AFTER_DAYS)
    assert check_staleness(borderline) is None
