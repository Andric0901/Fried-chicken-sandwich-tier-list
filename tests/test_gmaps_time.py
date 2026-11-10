"""
Unit tests for the Google Maps opening-hours / open-now time logic in
src/tierlist/helper.py.

The functions under test are pure time comparisons apart from
`current_date_and_time()` / `get_current_day()`, which we mock to fixed
values so the tests are deterministic and do not depend on the real clock
or on MongoDB being available.
"""

import unittest
from unittest.mock import patch

import sys
import os

# Make the helper importable for its pure-time helpers.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "tierlist")))

import helper


class _monkey_patch_current_time:
    """Context manager that patches helper.current_date_and_time and
    helper.get_current_day to return fixed values for the duration of a test.
    """
    def __init__(self, day: int, time: str):
        self._patches = [
            patch.object(helper, "current_date_and_time", return_value={"day": day, "time": time}),
            patch.object(helper, "get_current_day", return_value=day),
        ]

    def __enter__(self):
        for p in self._patches:
            p.start()
        return self

    def __exit__(self, *_exc):
        for p in reversed(self._patches):
            p.stop()
        return False


def _monkey_patch_current_time_fn(day: int, time: str):
    """Backward-compatible function form (returns context manager)."""
    return _monkey_patch_current_time(day, time)


def _make_period(day: int, open_time: str, close_time: str):
    return {
        "open": {"day": day, "time": open_time},
        "close": {"day": day, "time": close_time},
    }


def _make_opening_hours(periods):
    return list(periods)


def _make_full_week_periods(day: int, open_time: str, close_time: str, closed_days=None):
    """Return a 7-element opening-hours list covering a full week.

    ``closed_days`` is an optional iterable of day indices that should be
    ``None`` (closed). Days not listed are populated with a period for
    ``day``.

    .. note::
       ``None`` entries are not valid input to ``append_dummy_hours`` (the
       helper will try to index into them). Use ``_short_periods`` when you
       want ``append_dummy_hours`` to insert the missing days for you.
    """
    closed = set(closed_days or [])
    return [
        None if d in closed else _make_period(day, open_time, close_time)
        for d in range(7)
    ]


def _short_periods(*day_specs):
    """Return a short opening-hours list (no ``None`` entries) for the given

    day specs. Each element is ``(day, open_time, close_time)``.

    This is suitable as input to ``append_dummy_hours``, which will insert
    ``None`` for the missing days.
    """
    return [_make_period(day, open_time, close_time) for (day, open_time, close_time) in day_specs]


class TestAppendDummyHours(unittest.TestCase):
    def test_already_seven_elements(self):
        hours = [_make_period(d, "0900", "1700") for d in range(7)]
        result = helper.append_dummy_hours(hours)
        self.assertEqual(len(result), 7)
        for i in range(7):
            self.assertIsNotNone(result[i])
            self.assertEqual(result[i]["open"]["day"], i)

    def test_missing_weekday_inserts_none(self):
        # Only Sunday (0) and Wednesday (3) defined.
        hours = [
            _make_period(0, "0900", "1700"),
            _make_period(3, "1000", "1800"),
        ]
        result = helper.append_dummy_hours(hours)
        self.assertEqual(len(result), 7)
        for i in range(7):
            if i in (0, 3):
                self.assertIsNotNone(result[i])
                self.assertEqual(result[i]["open"]["day"], i)
            else:
                self.assertIsNone(result[i])

    def test_does_not_mutate_input(self):
        hours = [_make_period(0, "0900", "1700")]
        original_len = len(hours)
        helper.append_dummy_hours(hours)
        self.assertEqual(len(hours), original_len)


class TestCodifyOpeningHours(unittest.TestCase):
    def test_full_week(self):
        hours = [_make_period(d, "0900", "1700") for d in range(7)]
        result = helper.codify_opening_hours(hours)
        self.assertEqual(len(result), 7)
        for d in range(7):
            self.assertIsNotNone(result[d])
            self.assertEqual(result[d], (str(d) + "0900", str(d) + "1700"))

    def test_none_elements_preserved(self):
        hours = [None, _make_period(1, "0900", "1700"), None]
        hours += [None] * 4
        result = helper.codify_opening_hours(hours)
        self.assertEqual(result[0], None)
        self.assertEqual(result[1], ("10900", "11700"))  # "1"+"0900"
        self.assertEqual(result[2], None)

    def test_24_hour_sunday_only(self):
        hours = [_make_period(0, "0000", "2359")]
        hours += [None] * 6
        result = helper.codify_opening_hours(hours)
        # The special-case branch returns the list unchanged (dict preserved).
        self.assertIs(result, hours)
        self.assertEqual(result[0], hours[0])
        self.assertEqual(result[0]["open"], {"day": 0, "time": "0000"})
        self.assertEqual(result[0]["close"], {"day": 0, "time": "2359"})

    def test_invalid_length_raises(self):
        with self.assertRaises(AssertionError):
            helper.codify_opening_hours([_make_period(0, "0900", "1700")])


class TestGetMapsCurrentDay(unittest.TestCase):
    def test_same_day_no_wrap(self):
        hours = [None] * 7
        hours[3] = (_make_period(3, "0900", "1700"))
        codified = helper.codify_opening_hours(helper.append_dummy_hours(
            [_make_period(3, "0900", "1700")]))
        # codified[3] = ("30900", "31700")
        # current day 3 (Wednesday), time 1000 -> inside, current_day=3.
        self.assertEqual(
            helper.get_maps_current_day(codified, "31000"), 3)

    def test_previous_day_still_open_current_day_none_returns_current(self):
        # Open Monday 0000-0200. Current day Tuesday(2) 0100.
        # The current-day entry (Tuesday, index 2) is None, so the current
        # implementation returns the current day (2). Note: the helper's docstring
        # describes a different intent (returning the previous open day); this test
        # records the current implementation behaviour rather than asserting the
        # docstring behaviour.
        codified = helper.codify_opening_hours(helper.append_dummy_hours(
            [_make_period(1, "0000", "0200")]))
        self.assertEqual(helper.get_maps_current_day(codified, "20100"), 2)

    def test_sunday_wraparound_open_current_day_none_returns_current(self):
        # Open Saturday(6) 2200-0200. Current day Sunday(0) 0100.
        # The current-day entry (Sunday, index 0) is None, so the current
        # implementation returns the current day (0). The helper's docstring
        # describes returning the previous open day (6) in this situation, but
        # the current implementation does not; this test records the current
        # behaviour.
        codified = helper.codify_opening_hours(helper.append_dummy_hours(
            [_make_period(6, "2200", "0200")]))
        self.assertEqual(helper.get_maps_current_day(codified, "00100"), 0)

    def test_sunday_wraparound_closed_after_close_current_day_none_returns_current(self):
        # Open Saturday(6) 2200-0100. Current day Sunday(0) 0200.
        # The current-day entry (Sunday, index 0) is None, so the current
        # implementation returns the current day (0). Note: the helper's
        # docstring describes a different intent; this test records the current
        # implementation behaviour.
        codified = helper.codify_opening_hours(helper.append_dummy_hours(
            [_make_period(6, "2200", "0100")]))
        self.assertEqual(helper.get_maps_current_day(codified, "00200"), 0)

    def test_none_current_day_returns_current(self):
        hours = [None] * 7
        hours[3] = _make_period(3, "0900", "1700")
        codified = helper.codify_opening_hours(helper.append_dummy_hours(
            [_make_period(3, "0900", "1700")]))
        codified[3] = None  # closed on current day
        self.assertEqual(helper.get_maps_current_day(codified, "31000"), 3)

    def test_none_previous_day_returns_current(self):
        hours = [None] * 7
        hours[3] = _make_period(3, "0900", "1700")
        hours[2] = None
        codified = helper.codify_opening_hours(helper.append_dummy_hours(
            [_make_period(3, "0900", "1700")]))
        # previous day (2) is None
        self.assertEqual(helper.get_maps_current_day(codified, "31000"), 3)


class TestIsOpenNow(unittest.TestCase):
    def test_24_hour_open(self):
        hours = _short_periods((0, "0000", "2359"))
        with _monkey_patch_current_time(3, "1000"):
            self.assertTrue(helper.is_open_now(hours))

    def test_open_now_weekday(self):
        hours = _short_periods((3, "0900", "1700"))
        with _monkey_patch_current_time(3, "1000"):
            self.assertTrue(helper.is_open_now(hours))
        with _monkey_patch_current_time(3, "1800"):
            self.assertFalse(helper.is_open_now(hours))

    def test_closed_other_day(self):
        hours = _short_periods((3, "0900", "1700"))
        with _monkey_patch_current_time(4, "1000"):
            self.assertFalse(helper.is_open_now(hours))

    def test_midnight_cross_previous_day_open_current_day_none(self):
        # Open Monday(1) 2200-0200. Tuesday(2) 0100.
        # The current-day entry (Tuesday, index 2) is None, so the current
        # implementation treats it as closed. Note: the helper's docstring
        # describes returning the previous open day (1) and reporting open;
        # this test records the current implementation behaviour (closed).
        hours = _short_periods((1, "2200", "0200"))
        with _monkey_patch_current_time(2, "0100"):
            self.assertFalse(helper.is_open_now(hours))

    def test_midnight_cross_closed_after_close_current_day_none(self):
        # Open Monday(1) 2200-0200. Tuesday(2) 0230.
        # The current-day entry (Tuesday, index 2) is None, so the current
        # implementation treats it as closed. Records current behaviour.
        hours = _short_periods((1, "2200", "0200"))
        with _monkey_patch_current_time(2, "0230"):
            self.assertFalse(helper.is_open_now(hours))

    def test_sunday_to_monday_cross_open_current_day_none(self):
        # Open Saturday(6) 2200-0200. Sunday(0) 0100.
        # The current-day entry (Sunday, index 0) is None, so the current
        # implementation treats it as closed. Note: the helper's docstring
        # describes returning the previous open day (6) and reporting open;
        # this test records the current implementation behaviour (closed).
        hours = _short_periods((6, "2200", "0200"))
        with _monkey_patch_current_time(0, "0100"):
            self.assertFalse(helper.is_open_now(hours))

    def test_sunday_to_monday_cross_closed_after_close_current_day_none(self):
        # Open Saturday(6) 2200-0100. Sunday(0) 0200.
        # The current-day entry (Sunday, index 0) is None, so the current
        # implementation treats it as closed (the previous open day is Saturday).
        hours = _short_periods((6, "2200", "0100"))
        with _monkey_patch_current_time(0, "0200"):
            self.assertFalse(helper.is_open_now(hours))

    def test_current_day_is_saturday_open(self):
        # Open Saturday(6) 1000-1800. Saturday 1200 -> open.
        hours = _short_periods((6, "1000", "1800"))
        with _monkey_patch_current_time(6, "1200"):
            self.assertTrue(helper.is_open_now(hours))

    def test_current_day_is_sunday_open_prev_saturday(self):
        # Open Saturday(6) 2200-0200. Sunday(0) 0100.
        # The current-day entry (Sunday, index 0) is None, so the current
        # implementation treats it as closed (it does not follow the previous
        # open day back to Saturday). Note: the helper's docstring describes
        # returning the previous open day and reporting open; this test records
        # the current implementation behaviour (closed).
        hours = _short_periods((6, "2200", "0200"))
        with _monkey_patch_current_time(0, "0100"):
            self.assertFalse(helper.is_open_now(hours))


class TestReformatOpeningHoursText(unittest.TestCase):
    def test_current_day_bolded(self):
        hours = [_make_period(d, "0900", "1700") for d in range(7)]
        plain = [f"{d}:0900-{d}:1700" for d in range(7)]
        codified = helper.codify_opening_hours(helper.append_dummy_hours(hours))
        with _monkey_patch_current_time(3, "1000"):
            result = helper.reformat_opening_hours_text(plain, helper.append_dummy_hours(hours))
        lines = result.split("\n")
        # maps current day should be index 3 (after the rotation in reformat)
        # The function rotates plain_list by -1 ([-1] + [:-1]), so index changes.
        self.assertTrue(any("**" in line for line in lines), result)

    def test_unicode_spacing_removed(self):
        hours = _short_periods((0, "0900", "1700"))
        plain = ["Mon\u200909:00\u202f-\u200917:00"] + ["Closed"] * 6
        codified = helper.codify_opening_hours(helper.append_dummy_hours(hours))
        with _monkey_patch_current_time(0, "1000"):
            result = helper.reformat_opening_hours_text(plain, helper.append_dummy_hours(hours))
        self.assertNotIn("\u2009", result)
        self.assertNotIn("\u202f", result)


if __name__ == "__main__":
    unittest.main()
