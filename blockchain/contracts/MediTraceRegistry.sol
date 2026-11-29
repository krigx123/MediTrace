// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title MediTrace batch registry
/// @notice Stores an immutable fingerprint (SHA-256) of every medicine batch and
///         the custody history of its units. Only hashes, wallet addresses and
///         quantities go on-chain; no patient data is ever stored here.
contract MediTraceRegistry {
    struct Batch {
        bytes32 batchHash;     // SHA-256 of the canonical batch record held in MySQL
        address manufacturer;  // wallet that registered the batch
        uint256 quantity;      // units produced
        uint256 registeredAt;  // block timestamp
        bool exists;
    }

    /// batchKey = keccak256(batch_no)
    mapping(bytes32 => Batch) private batches;
    /// units of a batch currently held by each wallet
    mapping(bytes32 => mapping(address => uint256)) public holdings;

    event BatchRegistered(bytes32 indexed batchKey, string batchNo, bytes32 batchHash,
                          address indexed manufacturer, uint256 quantity, uint256 timestamp);
    event CustodyTransferred(bytes32 indexed batchKey, address indexed from, address indexed to,
                             uint256 quantity, uint256 timestamp);

    function registerBatch(string calldata batchNo, bytes32 batchHash, uint256 quantity) external {
        bytes32 key = keccak256(bytes(batchNo));
        require(!batches[key].exists, "DUPLICATE_BATCH");
        require(quantity > 0, "ZERO_QUANTITY");
        batches[key] = Batch(batchHash, msg.sender, quantity, block.timestamp, true);
        holdings[key][msg.sender] = quantity;
        emit BatchRegistered(key, batchNo, batchHash, msg.sender, quantity, block.timestamp);
    }

    /// @notice Only a current holder can move units it actually holds.
    function transferCustody(string calldata batchNo, address to, uint256 quantity) external {
        bytes32 key = keccak256(bytes(batchNo));
        require(batches[key].exists, "UNKNOWN_BATCH");
        require(to != address(0) && to != msg.sender, "BAD_RECEIVER");
        require(quantity > 0, "ZERO_QUANTITY");
        require(holdings[key][msg.sender] >= quantity, "NOT_HOLDER_OR_INSUFFICIENT");
        holdings[key][msg.sender] -= quantity;
        holdings[key][to] += quantity;
        emit CustodyTransferred(key, msg.sender, to, quantity, block.timestamp);
    }

    function getBatch(string calldata batchNo)
        external view
        returns (bytes32 batchHash, address manufacturer, uint256 quantity, uint256 registeredAt, bool exists)
    {
        Batch memory b = batches[keccak256(bytes(batchNo))];
        return (b.batchHash, b.manufacturer, b.quantity, b.registeredAt, b.exists);
    }

    function holdingOf(string calldata batchNo, address holder) external view returns (uint256) {
        return holdings[keccak256(bytes(batchNo))][holder];
    }
}
