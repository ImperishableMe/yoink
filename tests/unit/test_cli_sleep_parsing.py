import pytest
import typer

from yoink.cli import _parse_rate, _parse_sleep


def test_parse_sleep_range():
    lo, hi = _parse_sleep("5-15")
    assert lo == 5.0
    assert hi == 15.0


def test_parse_sleep_single():
    lo, hi = _parse_sleep("10")
    assert lo == hi == 10.0


def test_parse_sleep_zero():
    lo, hi = _parse_sleep("0")
    assert lo == hi == 0.0


def test_parse_sleep_float_range():
    lo, hi = _parse_sleep("2.5-7.5")
    assert lo == 2.5
    assert hi == 7.5


def test_parse_sleep_invalid():
    with pytest.raises(typer.BadParameter):
        _parse_sleep("abc")


def test_parse_sleep_inverted_range():
    with pytest.raises(typer.BadParameter):
        _parse_sleep("15-5")


def test_parse_rate_megabytes():
    assert _parse_rate("5M") == 5 * 1024 ** 2


def test_parse_rate_kilobytes():
    assert _parse_rate("500K") == 500 * 1024


def test_parse_rate_gigabytes():
    assert _parse_rate("1G") == 1024 ** 3
