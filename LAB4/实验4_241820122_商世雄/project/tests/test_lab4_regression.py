"""Three LAB3 defects and one control for a suspected partial write."""

from types import SimpleNamespace

import pytest

from stay.domain import BusinessError
from stay.pages import CalendarPage
from tests.conftest import command

START, END = "2026-11-15", "2026-11-16"


def test_duplicate_room_name_is_normalized(app, sessions):
    token = sessions["staff"]
    rooms = app.catalog.list_rooms(token)
    first, second = rooms
    with pytest.raises(BusinessError) as error:
        app.catalog.update_room(
            token,
            first["id"],
            f"  {second['name']}  ",
            first["capacity"],
            first["total_rooms"],
            first["version"],
        )
    assert error.value.code == "CONFLICT"
    assert app.catalog.list_rooms(token) == rooms


def test_calendar_edit_targets_the_selected_row(app, sessions):
    token = sessions["staff"]
    selected = app.catalog.calendar(token, 1, START, END)[0]
    previous = app.catalog.calendar(token, 2, START, END)[0]
    assert selected["version"] == previous["version"]
    page = SimpleNamespace(
        app=app,
        token=token,
        table=object(),
        selected=lambda _table: selected,
        room=SimpleNamespace(get=lambda: "2"),  # Unsubmitted filter change after selecting room 1.
        form=lambda *_: {"supply": "5", "price": "111", "sales": "可售"},
        refresh=lambda: None,
    )
    page.apply = CalendarPage.apply.__get__(page)
    CalendarPage.edit(page)
    assert app.catalog.calendar(token, 1, START, END)[0]["price_cents"] == 11100
    assert app.catalog.calendar(token, 2, START, END)[0] == previous


def test_search_limit_applies_after_availability_filter(app, sessions):
    with app.database.transaction() as conn:
        conn.execute(
            "UPDATE room_day SET sold_out=1 WHERE room_type_id IN (1,2) AND stay_date=?", (START,)
        )
        conn.executemany(
            "INSERT INTO room_type(hotel_id,name,capacity,total_rooms) VALUES(1,?,2,1)",
            [(f"未开放{i:03d}",) for i in range(200)],
        )
        # These rows sort after the first hotel's 202 rooms, but this one is sellable.
    result = app.pricing.search("南京", START, END, guests=2)
    assert [row["room_type_id"] for row in result] == [3]


def test_calendar_multi_day_conflict_rolls_back_first_day(app, sessions):
    staff = sessions["staff"]
    app.bookings.create(
        sessions["customer"], command(app, start=END, end="2026-11-17", rooms=2), "held"
    )
    before = app.catalog.calendar(staff, 1, START, "2026-11-17")
    with pytest.raises(BusinessError) as error:
        app.catalog.set_calendar(staff, 1, START, "2026-11-17", 1, "500")
    assert error.value.code == "CAPACITY_CONFLICT"
    assert app.catalog.calendar(staff, 1, START, "2026-11-17") == before
