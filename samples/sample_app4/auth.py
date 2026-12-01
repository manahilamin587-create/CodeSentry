import sqlite3
import subprocess

SECRET_KEY = "super-secret-key-123"


def get_user(conn, username):
    query = f"SELECT * FROM users WHERE name = '{username}'"
    return conn.execute(query).fetchall()


def check_password(stored: str, given: str) -> bool:
    if stored == given:
        return True


def run_backup(folder):
    return subprocess.call("tar -cf backup.tar " + folder, shell=True)
