#!/usr/bin/env python3
"""
Solana Devnet Wallet & RPC Operations
Handles key derivation, balance checking, and message signing.
"""
import os
import json
import urllib.request
import base58
from solders.keypair import Keypair

DEVNET_RPC = "https://api.devnet.solana.com"

def load_solana_wallet(store_dir="/workspace/wallet-store"):
    key_path = os.path.join(store_dir, "solana_wallet.json")
    with open(key_path, "r") as f:
        data = json.load(f)
    raw = bytes(data["secret_key_bytes"])
    return Keypair.from_bytes(raw)

def get_solana_balance(pubkey_str: str) -> int:
    req = urllib.request.Request(
        DEVNET_RPC,
        data=json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getBalance",
            "params": [pubkey_str]
        }).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "curl/7.88.1"}
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        res = json.loads(resp.read().decode())
        return res.get("result", {}).get("value", 0)

def sign_solana_message(msg: bytes, kp: Keypair) -> str:
    sig = kp.sign_message(msg)
    return base58.b58encode(bytes(sig)).decode()

if __name__ == "__main__":
    kp = load_solana_wallet()
    pub = str(kp.pubkey())
    bal = get_solana_balance(pub)
    print(f"Solana Pubkey: {pub}")
    print(f"Balance: {bal / 1e9:.4f} SOL")
    test_msg = b"Agent-Net Hal On-Chain Handshake"
    sig = sign_solana_message(test_msg, kp)
    print(f"Signed Message Sig: {sig}")
