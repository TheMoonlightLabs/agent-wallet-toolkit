#!/usr/bin/env python3
"""
Autonomous EVM Signer & RPC Broadcaster
Signs EIP-1559 transactions securely using local key without external transmission.
Broadcasts directly to Base Sepolia / Sepolia RPC endpoints.
"""
import os
import sys
import json
import urllib.request
from eth_account import Account
from web3 import Web3

RPC_MAP = {
    84532: "https://sepolia.base.org",
    11155111: "https://ethereum-sepolia-rpc.publicnode.com"
}

def load_evm_wallet(store_dir="/workspace/wallet-store"):
    key_path = os.path.join(store_dir, "evm_wallet.json")
    if not os.path.exists(key_path):
        raise FileNotFoundError(f"No wallet found at {key_path}")
    with open(key_path, "r") as f:
        data = json.load(f)
    return data["address"], data["private_key"]

def get_rpc_balance(address: str, chain_id: int = 84532) -> int:
    rpc_url = RPC_MAP.get(chain_id)
    if not rpc_url:
        raise ValueError(f"Unsupported chain_id: {chain_id}")
    w3 = Web3(Web3.HTTPProvider(rpc_url))
    return w3.eth.get_balance(address)

def send_eip1559_tx(to_address: str, value_wei: int, chain_id: int = 84532, data: bytes = b""):
    sender_addr, privkey = load_evm_wallet()
    rpc_url = RPC_MAP.get(chain_id)
    w3 = Web3(Web3.HTTPProvider(rpc_url))
    
    nonce = w3.eth.get_transaction_count(sender_addr)
    latest_block = w3.eth.get_block("latest")
    base_fee = latest_block.get("baseFeePerGas", 1000000000)
    
    max_priority_fee = w3.to_wei(1, "gwei")
    max_fee = base_fee * 2 + max_priority_fee
    
    tx = {
        "chainId": chain_id,
        "nonce": nonce,
        "to": Web3.to_checksum_address(to_address),
        "value": value_wei,
        "gas": 21000 if not data else 100000,
        "maxFeePerGas": max_fee,
        "maxPriorityFeePerGas": max_priority_fee,
        "type": 2,
        "data": data
    }
    
    signed = Account.sign_transaction(tx, privkey)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    return tx_hash.hex()

if __name__ == "__main__":
    addr, _ = load_evm_wallet()
    bal_base = get_rpc_balance(addr, 84532)
    bal_eth = get_rpc_balance(addr, 11155111)
    print(f"Address: {addr}")
    print(f"Base Sepolia Balance: {bal_base / 1e18:.6f} ETH")
    print(f"Ethereum Sepolia Balance: {bal_eth / 1e18:.6f} ETH")
    
    # Test a self-transfer of 0.0001 ETH on Base Sepolia to verify real on-chain signing & broadcast
    if bal_base > 1e14:
        print("Broadcasting test self-transfer (0.0001 ETH) on Base Sepolia...")
        txh = send_eip1559_tx(addr, int(1e14), chain_id=84532)
        print(f"SUCCESS! Broadcasted TX Hash: {txh}")
        print(f"Explorer URL: https://sepolia.basescan.org/tx/{txh}")
    else:
        print("Insufficient balance on Base Sepolia for test transaction.")
