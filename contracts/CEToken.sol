// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title CEToken (Community Engagement Token)
 * @dev Research prototype: a custom non-transferable balance ledger for Eco Energy Hub.
 * It is NOT ERC-5192 compliant (ERC-5192 specifies soulbound ERC-721 NFTs) and is not audited.
 * Balances represent governance entitlements recorded by an authorized oracle.
 * Known gaps (see README): SDP uniqueness, threshold attestations and Eq. (1) are not enforced.
 */
contract CEToken {
    string public name = "Community Engagement Token";
    string public symbol = "CET";
    uint8 public decimals = 18;

    address public admin;
    mapping(address => bool) public isAuthorizedOracle;
    mapping(address => bool) public isVerifiedIdentity;
    mapping(address => string) public sdpIdentifier; // Physical Service Delivery Point binding
    mapping(address => uint256) private _balances;

    event Transfer(address indexed from, address indexed to, uint256 value);
    event Locked(uint256 tokenId);
    event IdentityVerified(address indexed account, string sdpId);
    event OracleAuthorized(address indexed oracle, bool status);

    modifier onlyAdmin() {
        require(msg.sender == admin, "CET: Caller is not admin");
        _;
    }

    modifier onlyOracle() {
        require(isAuthorizedOracle[msg.sender], "CET: Caller is not an authorized oracle");
        _;
    }

    constructor() {
        admin = msg.sender;
        isAuthorizedOracle[msg.sender] = true; // Temporary bootstrap oracle
    }

    function setOracleAuthorization(address oracle, bool status) external onlyAdmin {
        isAuthorizedOracle[oracle] = status;
        emit OracleAuthorized(oracle, status);
    }

    /**
     * @dev Records a Service Delivery Point (SDP) identifier for an address.
     * Uniqueness of the SDP across addresses is NOT enforced in this prototype.
     */
    function verifyIdentity(address account, string calldata sdpId) external onlyOracle {
        require(bytes(sdpId).length > 0, "CET: Invalid SDP ID");
        isVerifiedIdentity[account] = true;
        sdpIdentifier[account] = sdpId;
        emit IdentityVerified(account, sdpId);
    }

    /**
     * @dev Mints CET when called by an authorized oracle. Threshold (k-of-m) attestation of meter
     * telemetry is a design requirement in the paper and is NOT implemented here.
     */
    function mint(address to, uint256 amount) external onlyOracle {
        require(isVerifiedIdentity[to], "CET: Account identity not bound to physical SDP");
        _balances[to] += amount;
        emit Transfer(address(0), to, amount);
        emit Locked(amount);
    }

    function balanceOf(address account) external view returns (uint256) {
        return _balances[account];
    }

    // Transfers are disabled: the ledger is non-transferable (this is not an ERC-5192 implementation)
    function transfer(address, uint256) external pure returns (bool) {
        revert("CET: Soulbound token - transfers disabled");
    }

    function transferFrom(address, address, uint256) external pure returns (bool) {
        revert("CET: Soulbound token - transfers disabled");
    }
}