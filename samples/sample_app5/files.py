import hashlib
import os
import requests


def file_checksum(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def fetch(url):
    return requests.get(url, verify=False).text


def read_config(path):
    f = open(path)
    data = f.read()
    return data


def first_word(text: str) -> str:
    words = text.split()
    return words[0] if words else None
