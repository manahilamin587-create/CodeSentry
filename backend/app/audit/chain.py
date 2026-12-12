"""Bridge to the local blockchain (web3.py).

Default: an in-process test chain (eth-tester), which needs no Node and no
extra program. It is wiped whenever the backend restarts, so service.py
re-anchors stored hashes on startup (see resync_after_restart).

Persistent chain (optional): set CHAIN_URL (and CONTRACT_ADDRESS) in backend/.env
to use a separate node such as `npx hardhat node`.
"""
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from web3 import EthereumTesterProvider, Web3

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

ARTIFACT = Path(__file__).resolve().parents[3] / "contracts" / "AuditLog.json"


class ChainError(Exception):
    pass


_state: dict = {"w3": None, "contract": None}
_enabled = True  # set_enabled(False) simulates a stopped chain (scenario S14)


def set_enabled(value: bool) -> None:
    global _enabled
    _enabled = value


def is_enabled() -> bool:
    return _enabled


def reset() -> None:
    """Forget the connection (used by tests)."""
    _state["w3"] = None
    _state["contract"] = None


def is_ephemeral() -> bool:
    return not os.getenv("CHAIN_URL")


def _contract():
    if not _enabled:
        raise ChainError("Chain not reachable")
    if _state["contract"] is not None:
        return _state["contract"]
    try:
        url = os.getenv("CHAIN_URL")
        if url:
            w3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 5}))
        else:
            w3 = Web3(EthereumTesterProvider())
        if not w3.is_connected():
            raise ChainError("Chain not reachable")
        artifact = json.loads(ARTIFACT.read_text(encoding="utf-8"))
        address = os.getenv("CONTRACT_ADDRESS")
        if address:
            contract = w3.eth.contract(
                address=Web3.to_checksum_address(address), abi=artifact["abi"]
            )
        else:
            factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
            tx = factory.constructor().transact({"from": w3.eth.accounts[0]})
            receipt = w3.eth.wait_for_transaction_receipt(tx)
            contract = w3.eth.contract(address=receipt.contractAddress, abi=artifact["abi"])
    except ChainError:
        raise
    except Exception as e:
        raise ChainError(f"Chain not reachable: {e}") from e
    _state["w3"], _state["contract"] = w3, contract
    return contract


def store_hash(record_id: int, hash_hex: str) -> str:
    """Write a hash to the chain. Returns the transaction id."""
    contract = _contract()
    w3 = _state["w3"]
    try:
        tx = contract.functions.store(record_id, bytes.fromhex(hash_hex)).transact(
            {"from": w3.eth.accounts[0]}
        )
        w3.eth.wait_for_transaction_receipt(tx)
        return Web3.to_hex(tx)
    except Exception as e:
        raise ChainError(f"Could not write to the chain: {e}") from e


def read_hash(record_id: int) -> str | None:
    """Hash stored on the chain for this record, or None if there is none."""
    contract = _contract()
    try:
        stored, _timestamp, exists = contract.functions.get(record_id).call()
    except Exception as e:
        raise ChainError(f"Could not read from the chain: {e}") from e
    return bytes(stored).hex() if exists else None


def read_count() -> int:
    """How many records the chain holds right now."""
    contract = _contract()
    try:
        return int(contract.functions.count().call())
    except Exception as e:
        raise ChainError(f"Could not read the count from the chain: {e}") from e