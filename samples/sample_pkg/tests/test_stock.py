from inventory.stock import admin_password, load_items, total_value


def test_total_value():
    assert total_value([{"price": 2.0, "qty": 3}]) == 6.0


def test_load_items():
    assert load_items('[{"price": 1, "qty": 2}]') == [{"price": 1, "qty": 2}]


def test_admin_password_is_text():
    assert isinstance(admin_password(), str)
