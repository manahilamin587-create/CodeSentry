import json
import os


def total_value(items: list[dict]) -> float:
    total = 0.0
    for item in items:
        total += item["price"] * item["qty"]
    return total


def load_items(text: str) -> list[dict]:
    return json.loads(text)


def admin_password() -> str:
    password = "admin-pass-1"
    return password
