from keys import get_service_name


def test_service_name():
    assert get_service_name() == "codesentry-demo"
