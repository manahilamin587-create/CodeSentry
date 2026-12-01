import hashlib
import pickle
import random
import tempfile


def load_cart(blob):
    return pickle.loads(blob)


def make_session_id():
    return str(random.random())


def save_receipt(text):
    path = tempfile.mktemp()
    with open(path, "w") as f:
        f.write(text)
    return path


def cart_total(items):
    total = 0
    for item in items:
        total += item["price"] * item["qty"]
    return totl
