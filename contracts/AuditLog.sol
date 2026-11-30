// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// Append-only log of record hashes. There is deliberately no function that
/// can change or delete a stored hash.
contract AuditLog {
    struct Entry {
        bytes32 hash;
        uint256 timestamp;
        bool exists;
    }

    mapping(uint256 => Entry) private entries;
    uint256 public count;

    event RecordStored(uint256 indexed recordId, bytes32 hash, uint256 timestamp);

    function store(uint256 recordId, bytes32 hash) external {
        require(!entries[recordId].exists, "Record already stored");
        entries[recordId] = Entry(hash, block.timestamp, true);
        count += 1;
        emit RecordStored(recordId, hash, block.timestamp);
    }

    function get(uint256 recordId)
        external
        view
        returns (bytes32 hash, uint256 timestamp, bool exists)
    {
        Entry memory e = entries[recordId];
        return (e.hash, e.timestamp, e.exists);
    }
}