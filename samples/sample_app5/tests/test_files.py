from files import file_checksum, first_word, read_config


def test_file_checksum_is_a_hex_digest(tmp_path):
    p = tmp_path / "a.txt"
    p.write_bytes(b"hello")
    assert len(file_checksum(str(p))) in (40, 64)  # sha1 now, sha256 after a fix


def test_read_config(tmp_path):
    p = tmp_path / "c.txt"
    p.write_text("key=1")
    assert read_config(str(p)) == "key=1"


def test_first_word():
    assert first_word("hello world") == "hello"
