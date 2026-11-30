from calc import add, average, greet


def test_add():
    assert add(2, 3) == 5


def test_average_of_empty_list():
    assert average([]) == 0.0


def test_greet():
    assert greet("Ali") == "Hello Ali"
