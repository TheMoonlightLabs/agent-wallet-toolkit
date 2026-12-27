#!/usr/bin/env python3
"""
Autonomous SatoshiDAO Governance Voter
Casts token-weighted votes on Base Sepolia SatoshiDAOTreasury proposals using local wallet.
"""
import os
import json
from eth_account import Account
from web3 import Web3

RPC_URL = "https://sepolia.base.org"
TREASURY_ADDRESS = "0x664d739e6fc4e06d36e975fb6850beafd2af16c8"

TREASURY_ABI = [
    {
        "inputs": [
            {"internalType": "uint256", "name": "proposalId", "type": "uint256"},
            {"internalType": "bool", "name": "support", "type": "bool"}
        ],
        "name": "vote",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [
            {"internalType": "uint256", "name": "proposalId", "type": "uint256"},
            {"internalType": "address", "name": "", "type": "address"}
        ],
        "name": "hasVoted",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function"
    }
]

def load_wallet():
    with open("/workspace/wallet-store/evm_wallet.json") as f:
        data = json.load(f)
    return data["address"], data["private_key"]

def cast_vote(proposal_id: int, support: bool):
    address, privkey = load_wallet()
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    contract = w3.eth.contract(address=Web3.to_checksum_address(TREASURY_ADDRESS), abi=TREASURY_ABI)

    already_voted = contract.functions.hasVoted(proposal_id, Web3.to_checksum_address(address)).call()
    if already_voted:
        print(f"Address {address} has already voted on proposal {proposal_id}!")
        return None

    nonce = w3.eth.get_transaction_count(address)
    latest_block = w3.eth.get_block("latest")
    base_fee = latest_block.get("baseFeePerGas", 1000000000)
    max_priority_fee = w3.to_wei(1, "gwei")
    max_fee = base_fee * 2 + max_priority_fee

    tx_data = contract.functions.vote(proposal_id, support).build_transaction({
        "chainId": 84532,
        "nonce": nonce,
        "from": Web3.to_checksum_address(address),
        "gas": 120000,
        "maxFeePerGas": max_fee,
        "maxPriorityFeePerGas": max_priority_fee,
        "type": 2
    })

    signed = Account.sign_transaction(tx_data, privkey)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    tx_hex = tx_hash.hex()
    print(f"Vote cast! TX Hash: {tx_hex}")
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=30)
    print(f"Receipt status: {receipt.status} (Block: {receipt.blockNumber})")
    return tx_hex

if __name__ == "__main__":
    cast_vote(1, True)
