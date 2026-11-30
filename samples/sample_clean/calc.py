"""A small, correct module: scanners should report nothing here."""


def add(a: int, b: int) -> int:
    return a + b


def average(numbers: list[float]) -> float:
    if not numbers:
        return 0.0
    return sum(numbers) / len(numbers)


def greet(name: str) -> str:
    return f"Hello {name}"
