"""A single vertical reservation scenario using real services and SQLite."""

from stay.domain import BookingCommand, Status


def test_reservation_lifecycle(app):
    customer = app.auth.login("customer", "Guest2026!")
    staff = app.auth.login("staff", "Staff2026!")
    admin = app.auth.login("admin", "Admin2026!")
    start, end, room = "2026-11-15", "2026-11-17", 1
    app.catalog.set_calendar(staff, room, start, "2026-11-16", 3, "199")
    app.catalog.set_calendar(staff, room, "2026-11-16", end, 3, "249")
    assert [row["reserved"] for row in app.catalog.calendar(staff, room, start, end)] == [0, 0]

    quote = app.pricing.quote(room, start, end, 2, 4)
    assert quote["total_cents"] == 89600
    command = BookingCommand(room, start, end, 2, 4, "集成测试", "13800138000", quote["quote_id"])
    created = app.bookings.create(customer, command, "lab4-create")
    assert created["status"] == Status.PENDING and created["version"] == 1
    assert [night["unit_price_cents"] for night in created["nights"]] == [19900, 24900]

    replay = app.bookings.create(customer, command, "lab4-create")
    assert replay["id"] == created["id"]
    assert len(app.bookings.list(customer)) == 1
    assert [row["reserved"] for row in app.catalog.calendar(staff, room, start, end)] == [2, 2]

    confirmed = app.bookings.transition(staff, created["id"], "confirm", 1, "lab4-confirm")
    assert confirmed["status"] == Status.CONFIRMED and confirmed["version"] == 2
    assert [row["reserved"] for row in app.catalog.calendar(staff, room, start, end)] == [2, 2]
    stats = app.reports.statistics(staff, start, start)
    assert (stats["orders"], stats["room_nights"]) == (1, 4)
    assert len(app.audit.query(staff, action="BOOKING_CREATE")) == 1

    cancelled = app.bookings.transition(customer, created["id"], "cancel", 2, "lab4-cancel")
    assert cancelled["status"] == Status.CANCELLED and cancelled["version"] == 3
    assert {night["allocation_state"] for night in cancelled["nights"]} == {"RELEASED"}
    assert [row["reserved"] for row in app.catalog.calendar(staff, room, start, end)] == [0, 0]
    assert app.reports.statistics(staff, start, start)["orders"] == 0
    assert any(n["booking_id"] == created["id"] for n in app.reports.notifications(staff))

    with app.database.read() as conn:
        count = conn.execute(
            "SELECT count(*) FROM request_record WHERE request_key LIKE 'lab4-%'"
        ).fetchone()[0]
    assert count == 3
    assert app.reports.diagnose(admin)["ok"]
