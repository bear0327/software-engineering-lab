"""Bottom-up integration of the reservation chain.

One group of tests joins seven production modules through their real interfaces, with a real
SQLite file (nothing is mocked):

    domain      value objects, validation, time rules        (BookingCommand, nights, cents)
    database    transaction / read connections, backup       (Database)
    security    login, sessions, role and ownership checks   (AuthService, AuthorizationPolicy)
    catalog     rooms, daily supply and price                (CatalogService)
    inventory   quotes and the net stock change per night    (PricingService, InventoryService)
    booking     order lifecycle, idempotent commands         (BookingService)
    audit       request replay and the audit trail           (CommandExecutor, AuditService)
    reports     statistics, notifications, consistency       (ReportService)
    maintenance expiry sweep and verified backup             (LifecycleJob)

The strategy is bottom-up: step 1 checks the lower layer on its own (domain + database +
security), each later step adds one layer on top and checks the boundary it introduces.
``test_integration_group_touches_at_least_five_modules`` measures, with a call tracer, which
production modules the group really executes, so the "at least five modules" rule is verified
instead of assumed.
"""

import sys
from pathlib import Path

import pytest

from stay.domain import BookingCommand, BusinessError, Status

START, END, ROOM = "2026-11-15", "2026-11-17", 1


def staff_calendar(app, staff):
    return [r["reserved"] for r in app.catalog.calendar(staff, ROOM, START, END)]


def test_step1_foundation_domain_database_security(app):
    """domain + database + security: identity is resolved from the database, not trusted."""
    token = app.auth.login("customer", "Guest2026!")
    actor = app.auth.current(token)
    assert actor.username == "customer" and actor.role == "CUSTOMER"
    with app.database.read() as connection:
        row = connection.execute("SELECT enabled FROM app_user WHERE id=?", (actor.id,)).fetchone()
    assert row["enabled"] == 1
    admin = app.auth.login("admin", "Admin2026!")
    app.auth.set_enabled(admin, app.auth.current(app.auth.login("staff", "Staff2026!")).id, False)
    with pytest.raises(BusinessError) as refused:
        app.auth.login("staff", "Staff2026!")
    assert refused.value.code == "AUTH_FAILED"


def test_step2_catalog_inventory_pricing(app):
    """+ catalog + inventory: staff changes price, the quote reads exactly that, per night."""
    staff = app.auth.login("staff", "Staff2026!")
    app.catalog.set_calendar(staff, ROOM, START, "2026-11-16", 3, "199")
    app.catalog.set_calendar(staff, ROOM, "2026-11-16", END, 3, "249")
    quote = app.pricing.quote(ROOM, START, END, 2, 4)
    assert [n["unit_cents"] for n in quote["nights"]] == [19900, 24900]
    assert quote["total_cents"] == 2 * (19900 + 24900) == 89600
    assert staff_calendar(app, staff) == [0, 0]


def test_step3_booking_audit_and_stock_change_together(app):
    """+ booking + audit: one command moves stock, the order and the audit trail as a unit."""
    staff = app.auth.login("staff", "Staff2026!")
    customer = app.auth.login("customer", "Guest2026!")
    app.catalog.set_calendar(staff, ROOM, START, END, 3, "200")
    quote = app.pricing.quote(ROOM, START, END, 2, 4)
    command = BookingCommand(ROOM, START, END, 2, 4, "集成测试", "13800138000", quote["quote_id"])

    created = app.bookings.create(customer, command, "k-create")
    assert created["status"] == Status.PENDING
    assert staff_calendar(app, staff) == [2, 2]
    assert [a["action"] for a in app.audit.query(staff, action="BOOKING_CREATE")] == [
        "BOOKING_CREATE"
    ]
    assert app.bookings.create(customer, command, "k-create")["id"] == created["id"]
    assert staff_calendar(app, staff) == [2, 2]  # replay did not take stock twice

    other = BookingCommand(ROOM, START, END, 2, 4, "集成测试", "13800138000", quote["quote_id"])
    with pytest.raises(BusinessError) as shortage:
        app.bookings.create(app.auth.login("customer2", "Guest2026!"), other, "k-other")
    assert shortage.value.code == "NO_ROOM"
    assert staff_calendar(app, staff) == [2, 2]  # the refused order left stock unchanged


def test_step4_lifecycle_reports_and_maintenance(app):
    """+ reports + maintenance: confirm, count, expire the rest, verify a backup of the result."""
    staff = app.auth.login("staff", "Staff2026!")
    customer = app.auth.login("customer", "Guest2026!")
    admin = app.auth.login("admin", "Admin2026!")
    app.catalog.set_calendar(staff, ROOM, START, END, 5, "200")

    def book(key, rooms):
        quote = app.pricing.quote(ROOM, START, END, rooms, 2)
        command = BookingCommand(
            ROOM, START, END, rooms, 2, "集成", "13800138000", quote["quote_id"]
        )
        return app.bookings.create(customer, command, key)

    kept, lapsed = book("a", 2), book("b", 1)
    app.bookings.transition(staff, kept["id"], "confirm", 1, "confirm-a")
    stats = app.reports.statistics(staff, START, START)
    assert (stats["orders"], stats["room_nights"]) == (1, 4)

    app.clock.advance(minutes=30)
    assert app.jobs.run()["lifecycle_changes"] == 1  # maintenance expired only the pending one
    assert staff_calendar(app, staff) == [2, 2]
    assert app.bookings.get(customer, lapsed["id"])["status"] == Status.EXPIRED
    assert any(n["booking_id"] == lapsed["id"] for n in app.reports.notifications(staff))

    manifest = app.jobs.backup(admin)
    assert manifest["diagnostics"]["ok"]
    assert app.reports.diagnose(admin)["ok"]


def test_step5_cross_hotel_staff_is_stopped_at_the_security_boundary(app):
    """security + booking + catalog: the same call, from another hotel, changes nothing."""
    staff, other_hotel = (
        app.auth.login("staff", "Staff2026!"),
        app.auth.login("staff2", "Staff2026!"),
    )
    customer = app.auth.login("customer", "Guest2026!")
    quote = app.pricing.quote(ROOM, START, END, 1, 2)
    command = BookingCommand(ROOM, START, END, 1, 2, "集成", "13800138000", quote["quote_id"])
    order = app.bookings.create(customer, command, "k")
    before = staff_calendar(app, staff)
    with pytest.raises(BusinessError) as refused:
        app.bookings.transition(other_hotel, order["id"], "confirm", 1, "x")
    assert refused.value.code == "FORBIDDEN"
    with pytest.raises(BusinessError):
        app.catalog.set_calendar(other_hotel, ROOM, START, END, 9, "1")
    assert staff_calendar(app, staff) == before
    assert app.bookings.get(customer, order["id"])["status"] == Status.PENDING


def test_integration_group_touches_at_least_five_modules(app):
    """Assert the group size with a tracer rather than trusting the module list above."""
    root = Path(sys.modules["stay"].__file__).parent.resolve()
    seen = set()

    def tracer(frame, event, _arg):
        if event == "call":
            path = Path(frame.f_code.co_filename).resolve()
            if root in path.parents and frame.f_code.co_name not in {"<module>", "<genexpr>"}:
                seen.add(path.stem)
        return None

    staff = app.auth.login("staff", "Staff2026!")
    customer = app.auth.login("customer", "Guest2026!")
    app.catalog.set_calendar(staff, ROOM, START, END, 3, "200")
    quote = app.pricing.quote(ROOM, START, END, 1, 2)
    command = BookingCommand(ROOM, START, END, 1, 2, "集成", "13800138000", quote["quote_id"])
    sys.setprofile(tracer)
    try:
        order = app.bookings.create(customer, command, "traced")
        app.bookings.transition(staff, order["id"], "confirm", 1, "traced-confirm")
        app.reports.statistics(staff, START, START)
        app.jobs.run()
    finally:
        sys.setprofile(None)
    required = {"booking", "audit", "inventory", "security", "database", "reports", "maintenance"}
    assert required <= seen, f"modules not executed: {sorted(required - seen)}"
    assert len(seen) >= 5
