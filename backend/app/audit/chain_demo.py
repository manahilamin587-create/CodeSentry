"""Deploy the AuditLog contract on the local test chain, store one hash and read it back.

Run from the backend folder:   python -m app.audit.chain_demo
"""
import hashlib

from app.audit import chain


def main() -> None:
    chain.reset()
    sample = hashlib.sha256(b"CodeSentry demo record").hexdigest()
    tx = chain.store_hash(1, sample)
    back = chain.read_hash(1)
    print(f"stored hash : {sample}")
    print(f"transaction : {tx}")
    print(f"read back   : {back}")
    print("MATCH" if back == sample else "MISMATCH")
    try:
        chain.store_hash(1, "f" * 64)
        print("ERROR: the contract accepted a second write (it must not)")
    except chain.ChainError:
        print("Second write to the same id was refused (immutable) - correct")


if __name__ == "__main__":
    main()