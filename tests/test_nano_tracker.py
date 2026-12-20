"""
Tests for Nano (XNO) whale tracker.
"""

import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from whale.nano import RAW_PER_XNO, NanoTracker, validate_nano_address


GENESIS = "nano_3t6k35gi95xu6tergt6p69ck76ogmitsa8mnijtpxm9fkcm736xtoncuohr3"


def test_validate_nano_address():
    assert validate_nano_address(GENESIS) is True
    assert validate_nano_address("xrb_" + GENESIS[5:]) is True
    # Same address with its last character changed must be rejected
    assert validate_nano_address(GENESIS[:-1] + "1") is False
    assert validate_nano_address("nano_1") is False
    assert validate_nano_address("") is False


def test_raw_to_xno_conversion():
    # 1 XNO = 10^30 raw
    assert Decimal("1000000000000000000000000000000") / RAW_PER_XNO == Decimal("1")
    assert Decimal("1500000000000000000000000000000") / RAW_PER_XNO == Decimal("1.5")


@pytest.mark.asyncio
async def test_get_account_transactions_filters_confirmed_sends(monkeypatch):
    tracker = NanoTracker()
    tracker._xno_price = 1.0
    tracker.min_value_usd = 50000

    async def fake_rpc(action, **params):
        if action == "account_history":
            return {"history": [
                {"hash": "send_big", "type": "send"},
                {"hash": "send_small", "type": "send"},
                {"hash": "send_unconfirmed", "type": "send"},
                {"hash": "recv_one", "type": "receive"},
            ]}
        if action == "blocks_info":
            return {"blocks": {
                "send_big": {
                    "confirmed": "true",
                    "local_timestamp": "1700000000",
                    "subtype": "send",
                    "amount": "100000000000000000000000000000000000",  # 100000 XNO
                    "contents": {"link_as_account": "nano_1111111111111111111111111111111111111111111111111111hifc8npp"},
                },
                "send_unconfirmed": {
                    "confirmed": "false",
                    "subtype": "send",
                    "amount": "200000000000000000000000000000000000",  # 200000 XNO
                    "contents": {"link_as_account": "nano_1111111111111111111111111111111111111111111111111111hifc8npp"},
                },
                "send_small": {
                    "confirmed": "true",
                    "subtype": "send",
                    "amount": "1000000000000000000000000000000",  # 1 XNO
                    "contents": {"link_as_account": "nano_1111111111111111111111111111111111111111111111111111hifc8npp"},
                },
            }}
        return {}

    monkeypatch.setattr(tracker, "_rpc", fake_rpc)

    txs = await tracker.get_account_transactions(GENESIS, limit=10)

    assert len(txs) == 1
    assert txs[0].tx_hash == "send_big"
    assert txs[0].amount_xno == Decimal("100000")
    assert txs[0].confirmed is True
    assert txs[0].timestamp.timestamp() == 1700000000
