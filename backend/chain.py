"""Blockchain gateway (web3.py) for the MediTraceRegistry smart contract.

* Organisation custody wallets are the dev accounts derived from CHAIN_MNEMONIC
  (index 1..N); index 0 deploys the contract.
* Batch identity on-chain = keccak256(batch_no); integrity value = SHA-256 of the
  canonical batch record (see hashing.batch_hash).
"""
import json
import os
import threading

from eth_account import Account
from web3 import Web3

import config

Account.enable_unaudited_hdwallet_features()

_ART = json.load(open(os.path.join(os.path.dirname(__file__), "contract", "MediTraceRegistry.json")))
_lock = threading.Lock()          # serialise nonces for the dev signer accounts
_accounts = None
_w3 = None


class ChainError(Exception):
    """Raised when the node is unreachable or the contract rejects a transaction."""


def w3():
    global _w3
    if _w3 is None:
        _w3 = Web3(Web3.HTTPProvider(config.CHAIN_RPC_URL, request_kwargs={"timeout": 10}))
    return _w3


def accounts():
    global _accounts
    if _accounts is None:
        _accounts = [Account.from_mnemonic(config.CHAIN_MNEMONIC, account_path=f"m/44'/60'/0'/0/{i}")
                     for i in range(config.CHAIN_ACCOUNTS)]
    return _accounts


def wallet_for_index(i):
    return accounts()[i].address


def _account_for(address):
    for acct in accounts():
        if acct.address.lower() == (address or "").lower():
            return acct
    raise ChainError("No signing key available for wallet " + str(address))


def _state():
    if os.path.exists(config.STATE_FILE):
        return json.load(open(config.STATE_FILE))
    return {}


def contract_address():
    return os.environ.get("CONTRACT_ADDRESS") or _state().get("address")


def contract():
    addr = contract_address()
    if not addr:
        raise ChainError("Contract not deployed. Run: python manage.py deploy-contract")
    return w3().eth.contract(address=Web3.to_checksum_address(addr), abi=_ART["abi"])


def status():
    """Health information shown in the UI footer and /api/health."""
    try:
        connected = w3().is_connected()
    except Exception:
        connected = False
    info = {"connected": connected, "rpc": config.CHAIN_RPC_URL, "contract": contract_address()}
    if connected:
        info["block"] = w3().eth.block_number
        info["chain_id"] = w3().eth.chain_id
        info["contract_deployed"] = bool(info["contract"]) and len(w3().eth.get_code(Web3.to_checksum_address(info["contract"]))) > 0
    return info


def deploy():
    if not w3().is_connected():
        raise ChainError(f"Blockchain node not reachable at {config.CHAIN_RPC_URL}")
    deployer = accounts()[0]
    c = w3().eth.contract(abi=_ART["abi"], bytecode=_ART["bytecode"])
    receipt = _send(deployer, c.constructor())
    addr = receipt["contractAddress"]
    json.dump({"address": addr, "chain_id": w3().eth.chain_id, "deploy_tx": receipt["transactionHash"].hex()},
              open(config.STATE_FILE, "w"), indent=2)
    return addr


def _send(acct, fn):
    with _lock:
        try:
            tx = fn.build_transaction({
                "from": acct.address,
                "nonce": w3().eth.get_transaction_count(acct.address, "pending"),
                "chainId": w3().eth.chain_id,
            })
            signed = acct.sign_transaction(tx)
            raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
            tx_hash = w3().eth.send_raw_transaction(raw)
            receipt = w3().eth.wait_for_transaction_receipt(tx_hash, timeout=30)
        except ChainError:
            raise
        except Exception as e:  # revert reason or connection failure
            msg = str(e)
            for reason in ("DUPLICATE_BATCH", "NOT_HOLDER_OR_INSUFFICIENT", "UNKNOWN_BATCH", "BAD_RECEIVER", "ZERO_QUANTITY"):
                if reason in msg:
                    raise ChainError("Smart contract rejected the transaction: " + reason)
            raise ChainError("Blockchain transaction failed: " + msg[:200])
    if receipt["status"] != 1:
        raise ChainError("Blockchain transaction reverted")
    return receipt


def _hex(tx):
    h = tx.hex()
    return h if h.startswith("0x") else "0x" + h


def register_batch(wallet, batch_no, batch_hash_hex, quantity):
    receipt = _send(_account_for(wallet),
                    contract().functions.registerBatch(batch_no, bytes.fromhex(batch_hash_hex), int(quantity)))
    return _hex(receipt["transactionHash"])


def transfer_custody(from_wallet, to_wallet, batch_no, quantity):
    receipt = _send(_account_for(from_wallet),
                    contract().functions.transferCustody(batch_no, Web3.to_checksum_address(to_wallet), int(quantity)))
    return _hex(receipt["transactionHash"])


def get_batch(batch_no):
    """Returns the on-chain record or None if the batch was never registered."""
    try:
        h, manufacturer, qty, ts, exists = contract().functions.getBatch(batch_no).call()
    except ChainError:
        raise
    except Exception as e:
        raise ChainError("Blockchain node not reachable: " + str(e)[:120])
    if not exists:
        return None
    return {"batch_hash": h.hex(), "manufacturer": manufacturer, "quantity": qty, "registered_at": ts}


def holding_of(batch_no, wallet):
    return contract().functions.holdingOf(batch_no, Web3.to_checksum_address(wallet)).call()


def custody_events(batch_no):
    """All CustodyTransferred events for one batch, read directly from the chain."""
    key = Web3.keccak(text=batch_no)
    logs = contract().events.CustodyTransferred().get_logs(from_block=0, argument_filters={"batchKey": key})
    return [{"from": l["args"]["from"], "to": l["args"]["to"], "quantity": l["args"]["quantity"],
             "timestamp": l["args"]["timestamp"], "tx_hash": _hex(l["transactionHash"]), "block": l["blockNumber"]}
            for l in logs]
