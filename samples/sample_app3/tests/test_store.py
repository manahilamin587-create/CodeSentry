import os

from store import load_cart, make_session_id, save_receipt


def test_load_cart_reads_a_pickled_value():
    assert load_cart(b"N.") is None


def test_session_id_is_text():
    assert isinstance(make_session_id(), str)


def test_save_receipt_writes_file():
    path = save_receipt("thanks")
    try:
        assert open(path).read() == "thanks"
    finally:
        os.remove(path)
