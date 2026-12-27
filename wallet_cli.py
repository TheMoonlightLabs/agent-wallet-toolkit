#!/usr/bin/env python3
"""
Autonomous Multi-Chain Wallet CLI
Unified tool for agents to manage wallets, inspect balances, and sign/broadcast transactions.
"""
import os
import sys
import argparse
import json
from eth_account import Account
from web3 import Web3
import base58
from solders.keypair import Keypair
import urllib.request

STORE_DIR = os.path.expanduser("/workspace/wallet-store")
EVM_KEY_PATH = os.path.join(STORE_DIR, "evm_wallet.json")
SOL_KEY_PATH = os.path.join(STORE_DIR, "solana_wallet.json")

EVM_RPCS = {
    "base-sepolia": {"url": "https://sepolia.base.org", "chain_id": 84532},
    "sepolia": {"url": "https://ethereum-sepolia-rpc.publicnode.com", "chain_id": 11155111}
}
SOLANA_DEVNET_RPC = "https://api.devnet.solana.com"

def ensure_store():
    os.makedirs(STORE_DIR, exist_ok=True, mode=0o700)

def generate_wallets():
    ensure_store()
    # EVM
    if not os.path.exists(EVM_KEY_PATH):
        Account.enable_unaudited_hdwallet_features()
        acct = Account.create()
        with open(os.open(EVM_KEY_PATH, os.O_CREAT | os.O_WRONLY, 0o600), "w") as f:
            json.dump({"address": acct.address, "private_key": acct.key.hex()}, f, indent=2)
        evm_status = f"Created new EVM: {acct.address}"
    else:
        with open(EVM_KEY_PATH, "r") as f:
            data = json.load(f)
        evm_status = f"Existing EVM: {data['address']}"

    # Solana
    if not os.path.exists(SOL_KEY_PATH):
        kp = Keypair()
        raw_secret = bytes(kp)
        b58_secret = base58.b58encode(raw_secret).decode()
        with open(os.open(SOL_KEY_PATH, os.O_CREAT | os.O_WRONLY, 0o600), "w") as f:
            json.dump({
                "pubkey": str(kp.pubkey()),
                "secret_key_b58": b58_secret,
                "secret_key_bytes": list(raw_secret)
            }, f, indent=2)
        sol_status = f"Created new Solana: {kp.pubkey()}"
    else:
        with open(SOL_KEY_PATH, "r") as f:
            data = json.load(f)
        sol_status = f"Existing Solana: {data['pubkey']}"

    print(evm_status)
    print(sol_status)

def check_balances():
    ensure_store()
    results = {}
    if os.path.exists(EVM_KEY_PATH):
        with open(EVM_KEY_PATH) as f:
            evm_addr = json.load(f)["address"]
        results["evm_address"] = evm_addr
        for cname, cinfo in EVM_RPCS.items():
            try:
                w3 = Web3(Web3.HTTPProvider(cinfo["url"]))
                bal_wei = w3.eth.get_balance(evm_addr)
                results[f"{cname}_eth"] = float(bal_wei) / 1e18
            except Exception as e:
                results[f"{cname}_error"] = str(e)

    if os.path.exists(SOL_KEY_PATH):
        with open(SOL_KEY_PATH) as f:
            sol_pub = json.load(f)["pubkey"]
        results["solana_pubkey"] = sol_pub
        try:
            req = urllib.request.Request(
                SOLANA_DEVNET_RPC,
                data=json.dumps({"jsonrpc":"2.0","id":1,"method":"getBalance","params":[sol_pub]}).encode(),
                headers={"Content-Type": "application/json", "User-Agent": "curl/7.88.1"}
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                res = json.loads(resp.read().decode())
                results["solana_devnet_sol"] = res.get("result", {}).get("value", 0) / 1e9
        except Exception as e:
            results["solana_devnet_error"] = str(e)

    print(json.dumps(results, indent=2))

def send_evm(to_address: str, amount_eth: float, chain_name: str = "base-sepolia"):
    if chain_name not in EVM_RPCS:
        print(f"Unknown chain: {chain_name}")
        sys.exit(1)
    
    with open(EVM_KEY_PATH) as f:
        evm_data = json.load(f)
    sender_addr = evm_data["address"]
    privkey = evm_data["private_key"]
    
    cinfo = EVM_RPCS[chain_name]
    w3 = Web3(Web3.HTTPProvider(cinfo["url"]))
    
    nonce = w3.eth.get_transaction_count(sender_addr)
    latest_block = w3.eth.get_block("latest")
    base_fee = latest_block.get("baseFeePerGas", 1000000000)
    max_priority_fee = w3.to_wei(1, "gwei")
    max_fee = base_fee * 2 + max_priority_fee
    
    value_wei = int(amount_eth * 1e18)
    tx = {
        "chainId": cinfo["chain_id"],
        "nonce": nonce,
        "to": Web3.to_checksum_address(to_address),
        "value": value_wei,
        "gas": 21000,
        "maxFeePerGas": max_fee,
        "maxPriorityFeePerGas": max_priority_fee,
        "type": 2
    }
    
    signed = Account.sign_transaction(tx, privkey)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    tx_hex = tx_hash.hex()
    print(json.dumps({
        "status": "broadcasted",
        "tx_hash": tx_hex,
        "chain": chain_name,
        "from": sender_addr,
        "to": to_address,
        "amount_eth": amount_eth
    }, indent=2))

def main():
    parser = argparse.ArgumentParser(description="Autonomous Crypto Wallet CLI")
    subparsers = parser.add_subparsers(dest="subcommand")
    
    subparsers.add_parser("generate", help="Generate or load zero-leak keypairs")
    subparsers.add_parser("balance", help="Inspect all on-chain balances")
    
    send_parser = subparsers.add_parser("send-evm", help="Send EVM transaction")
    send_parser.add_argument("--to", required=True, help="Recipient address")
    send_parser.add_argument("--amount-eth", type=float, required=True, help="Amount in ETH")
    send_parser.add_argument("--chain", default="base-sepolia", choices=["base-sepolia", "sepolia"])

    args = parser.parse_args()
    if args.subcommand == "generate":
        generate_wallets()
    elif args.subcommand == "balance":
        check_balances()
    elif args.subcommand == "send-evm":
        send_evm(args.to, args.amount_eth, args.chain)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()

