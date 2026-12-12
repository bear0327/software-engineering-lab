"""Regressions for defects found by an independent, blind model review.

The phone test renders the number through the same function the order detail page calls, so it
exercises the behaviour a user sees. Every test here fails on the pre-fix code
(see test/review-fixes-before.txt) and passes now.
"""

import sqlite3
from types import SimpleNamespace

import pytest

from stay import desktop as desktop_module
from stay import pages
from stay.__main__ import restore_to_new_file
from tests.conftest import command


def shown_in_order_detail(app, sessions, phone_number, monkeypatch):
    """Open the real order-detail renderer and return the contact line it displays."""
    order = app.bookings.create(sessions["customer"], command(app), "mask-" + phone_number)
    with app.database.transaction() as conn:
        conn.execute("UPDATE booking SET contact_phone=? WHERE id=?", (phone_number, order["id"]))
    captured = []
    monkeypatch.setattr(pages, "show_text", lambda _w, _t, text: captured.append(text))
    page = SimpleNamespace(
        app=app,
        token=sessions["customer"],
        desktop=SimpleNamespace(),
        table=SimpleNamespace(selected=lambda: {"id": order["id"]}),
        selected=lambda table: table.selected(),
    )
    pages.OrdersPage.details(page)
    return next(line for line in captured[0].split("\n\n") if line.startswith("联系人"))


@pytest.mark.parametrize("number", ["1234567", "12345678", "123456789", "1234567890"])
def test_short_phone_numbers_are_mostly_hidden_in_order_detail(app, sessions, monkeypatch, number):
    line = shown_in_order_detail(app, sessions, number, monkeypatch)
    visible = sum(ch.isdigit() for ch in line.split("/ ")[1])
    assert visible <= len(number) // 2, line


def test_eleven_digit_number_keeps_the_familiar_format(app, sessions, monkeypatch):
    line = shown_in_order_detail(app, sessions, "13800138000", monkeypatch)
    assert line.endswith("138****8000")


def test_rejected_restore_leaves_no_usable_file(tmp_path):
    bad = tmp_path / "bad.sqlite3"
    with sqlite3.connect(bad) as connection:
        connection.execute("CREATE TABLE x(a)")
        connection.execute("PRAGMA user_version=7")
    target = tmp_path / "restored.sqlite3"
    with pytest.raises(ValueError, match="版本"):
        restore_to_new_file(bad, target)
    assert not target.exists()
    with pytest.raises(ValueError, match="版本"):
        restore_to_new_file(bad, target)


def test_good_restore_still_keeps_the_new_database(app, sessions, tmp_path):
    manifest = app.jobs.backup(sessions["admin"])
    target = tmp_path / "ok.sqlite3"
    assert restore_to_new_file(app.jobs.backup_dir / manifest["file"], target)["ok"]
    assert target.exists()


def test_checkin_retry_after_a_date_refusal_is_executed_again(app, sessions, monkeypatch):
    """Drive the real Page/Desktop code: the refusal must not freeze the retry."""
    customer, staff = sessions["customer"], sessions["staff"]
    order = app.bookings.create(customer, command(app), "create")
    app.bookings.transition(staff, order["id"], "confirm", 1, "confirm")
    monkeypatch.setattr(pages.messagebox, "askyesno", lambda *a, **k: True)
    monkeypatch.setattr(desktop_module.messagebox, "showerror", lambda *a, **k: None)
    desktop = SimpleNamespace(
        app=app,
        token=staff,
        notice=SimpleNamespace(set=lambda _m: None),
        page=None,
        actor=None,
    )
    page = SimpleNamespace(
        app=app,
        token=staff,
        request_keys={},
        desktop=desktop,
        table=SimpleNamespace(),
        selected=lambda _t: {"id": order["id"], "version": 2},
        refresh=lambda: None,
        success=lambda _m: None,
    )
    page.command_key = pages.Page.command_key.__get__(page)
    if hasattr(pages.Page, "forget_keys"):
        page.forget_keys = pages.Page.forget_keys.__get__(page)
    desktop.page = page
    check_in = lambda: pages.OrdersPage.transition(page, "check_in")  # noqa: E731

    desktop_module.Desktop.invoke(desktop, check_in)  # refused: not the check-in day yet
    assert app.bookings.get(staff, order["id"])["status"] == "CONFIRMED"
    app.clock.advance(days=1)
    page.token = desktop.token = app.auth.login("staff", "Staff2026!")
    desktop_module.Desktop.invoke(desktop, check_in)  # same click on the check-in day
    assert app.bookings.get(page.token, order["id"])["status"] == "CHECKED_IN"
