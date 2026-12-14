#!/usr/bin/env python3
"""Deploy Verdict to GenLayer Studio (studionet) and run a demo judgment.

Usage:
    pip install genlayer-py
    CONTRIBUTOR_KEY_FILE=/path/to/private-key-file python scripts/deploy.py

The key file must contain only the hex private key of a wallet funded with
test GEN on Studio. The key is read into memory, never printed or stored.
Test GEN only — never use a wallet holding real assets.
"""

import json
import os
import sys
from pathlib import Path

from genlayer_py import create_account, create_client, studionet

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "contracts" / "verdict.py"
DEPLOYMENT = ROOT / "deployment.json"

DEMO = {
    "topic": "Should cities ban private cars from downtown areas?",
    "argument_a": (
        "Downtown car bans cut air pollution and traffic deaths, free up "
        "street space for buses, bikes and pedestrians, and studies of "
        "cities that tried it show retail footfall rises rather than falls."
    ),
    "argument_b": (
        "A blanket ban punishes people who cannot use transit — shift "
        "workers, carers, tradespeople carrying tools — and simply pushes "
        "traffic and emissions into surrounding neighbourhoods instead."
    ),
}


def load_account():
    key_file = os.environ.get("CONTRIBUTOR_KEY_FILE")
    if not key_file:
        sys.exit("set CONTRIBUTOR_KEY_FILE to a file containing the deployer key")
    key = Path(key_file).read_text().strip()
    return create_account(key)


def tx_hex(tx) -> str:
    h = tx.hex() if hasattr(tx, "hex") else str(tx)
    return h if h.startswith("0x") else "0x" + h


def fees_for_write(client, address, function_name, account, args):
    est = client.estimate_transaction_fees_for_write(
        address=address, function_name=function_name, account=account,
        args=args, value=0,
    )
    return {"distribution": est["distribution"], "feeValue": est["feeValue"]}


def main() -> None:
    client = create_client(chain=studionet)
    account = load_account()
    print(f"deployer: {account.address}")
    print(f"balance:  {client.get_balance(account.address) / 1e18:g} test GEN")

    code = CONTRACT.read_text()
    schema = client.get_contract_schema_for_code(code)
    print(f"schema ok: {json.dumps(schema)[:200]}...")

    if DEPLOYMENT.exists() and "--redeploy" not in sys.argv:
        deployment = json.loads(DEPLOYMENT.read_text())
        address = deployment["contract_address"]
        print(f"reusing deployed contract: {address}")
    else:
        est = client.estimate_transaction_fees()
        fees = {"distribution": est["distribution"], "feeValue": est["feeValue"]}
        deploy_tx = client.deploy_contract(
            code=code, account=account, args=[], fees=fees
        )
        deploy_hash = tx_hex(deploy_tx)
        print(f"deploy tx: {deploy_hash}")
        receipt = client.wait_for_transaction_receipt(
            deploy_hash, wait_until="decided", interval=3000, retries=60,
            full_transaction=True,
        )
        address = _contract_address(receipt)
        print(f"contract:  {address}")
        deployment = {
            "network": "GenLayer Studio (studionet)",
            "chain_id": 61999,
            "rpc_url": "https://studio.genlayer.com/api",
            "contract_address": address,
            "deploy_tx": deploy_hash,
        }
        DEPLOYMENT.write_text(json.dumps(deployment, indent=2) + "\n")

    args = [DEMO["topic"], DEMO["argument_a"], DEMO["argument_b"]]
    fees = fees_for_write(client, address, "judge", account, args)
    judge_tx = client.write_contract(
        address=address, function_name="judge", account=account,
        args=args, value=0, fees=fees,
    )
    judge_hash = tx_hex(judge_tx)
    print(f"judge tx:  {judge_hash}")
    client.wait_for_transaction_receipt(
        judge_hash, wait_until="decided", interval=3000, retries=90,
        full_transaction=True,
    )
    latest = client.read_contract(
        address=address, function_name="get_latest", args=[], account=account
    )
    print("latest verdict on-chain:")
    print(json.dumps(json.loads(latest), indent=2))

    deployment["demo_judge_tx"] = judge_hash
    deployment["demo_verdict"] = json.loads(latest)
    DEPLOYMENT.write_text(json.dumps(deployment, indent=2) + "\n")
    print(f"wrote {DEPLOYMENT}")


def _contract_address(receipt) -> str:
    """Extract the deployed contract address from a decided receipt."""
    data = receipt if isinstance(receipt, dict) else getattr(receipt, "__dict__", {})
    for key in ("contract_address", "contractAddress", "recipient", "to_address", "to"):
        value = data.get(key) if isinstance(data, dict) else None
        if value and str(value).startswith("0x") and len(str(value)) == 42:
            return str(value)
    # Fall back: scan the serialized receipt for an address-like field
    # labelled as the contract/recipient.
    text = json.dumps(data, default=str)
    raise SystemExit(
        "could not find contract address in deploy receipt; inspect it "
        f"manually. Receipt keys: {list(data) if isinstance(data, dict) else type(receipt)}"
    )


if __name__ == "__main__":
    main()
