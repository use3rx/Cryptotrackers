import os
import time
import base64
import hashlib
import secrets
import requests
from cryptography.fernet import Fernet
from web3 import Web3
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

# ================= ENV VARS (SET IN HOSTING PANEL) =================
BOT_TOKEN = os.environ.get("9099693333:AAGytPV-Iyt8ZAs2L9nEkcv37AyXZ80Mzeg", "")
ADMIN_ID = int(os.environ.get("6120204556", "0"))
ENC_HOT_WALLET_KEY = os.environ.get("d754520459fac0f97eea8e8a2e5451cbc5eefccaf8fbbc3a625b1641b122d62b", "")
HOT_WALLET_PASSPHRASE = os.environ.get("RAJ@1234", "")
BSC_RPC = os.environ.get("BSC_RPC", "https://bsc-dataseed.binance.org/")

# ================= CHAIN & ADDRESSES =================
USDT_BEP20 = Web3.to_checksum_address("0x55d398326f99059fF775485246999027B3197955")
ERC20_ABI = [
    {
        "constant": False,
        "inputs": [
            {"name": "_to", "type": "address"},
            {"name": "_value", "type": "uint256"},
        ],
        "name": "transfer",
        "outputs": [{"name": "", "type": "bool"}],
        "type": "function",
    }
]

# Replace placeholders with your real deposit addresses
ADDRESSES = {
    "bep20": ("USDT (BEP20)", "0x897743699461cf9caB4Be44D3790760B00E67B20"),
    "Poly": ("USDT (Polygon)", "0x897743699461cf9caB4Be44D3790760B00E67B20"),
    "trc20": ("USDT (TRC20)", "TKnTw64c6vAwmgw8orUzBW7ndGvzUWEuWu"),
    "ton": ("TON", "UQDBtRLXMVRnlViA-9fyo6OB5-byvjxYv31o3x8iI4mIA5iH"),
    "ltc": ("Litecoin", "ltc1q6rz8j5m0e7xx6sy0k00y9pjpt8apj4vhsssuk5"),
}

# ================= CUSTOM / PREMIUM EMOJI IDS =================
# Paste numeric custom_emoji_id values; leave "" to use fallback emojis.
EMOJI_IDS = {
    "bolt": "6314534766246896317",   # /start banner
    "card": "5902002809573740949",   # deposit addresses (/usdtbnb, /addrs)
    "ok": "5902002809573740949",     # confirmed payout / success
    "warn": "5893081007153746175",   # unauthorized / error alert
    "coin": "5893382531037794941",   # /price tracker
    "tx": "5893365462837760511",     # /tx hash lookup
    "bal": "5471905209754099651",    # /ltcbal balance check
    "pay": "5893473283696759404",    # staged /pay payout
}


def e(name: str, fallback: str) -> str:
    eid = EMOJI_IDS.get(name, "").strip()
    if eid:
        return f'<tg-emoji emoji-id="{eid}">{fallback}</tg-emoji>'
    return fallback


PENDING = {}


# ================= HELPERS =================
def is_admin_dm(update: Update) -> bool:
    return bool(
        update.effective_user
        and update.effective_chat
        and update.effective_user.id == ADMIN_ID
        and update.effective_chat.type == "private"
    )


def decrypt_key() -> str:
    if not ENC_HOT_WALLET_KEY or not HOT_WALLET_PASSPHRASE:
        raise RuntimeError("Missing ENC_HOT_WALLET_KEY or HOT_WALLET_PASSPHRASE")
    digest = hashlib.sha256(HOT_WALLET_PASSPHRASE.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest)).decrypt(
        ENC_HOT_WALLET_KEY.encode("utf-8")
    ).decode("utf-8")


async def reply_smart(update: Update, html: str):
    msg = update.message
    target = msg.reply_to_message or msg
    await target.reply_text(html, parse_mode="HTML")


# ================= COMMANDS =================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cmds = ", ".join(f"<code>/{k}</code>" for k in ADDRESSES)
    text = (
        f"{e('bolt', '⚡')} <b>Crypto Bot Ready</b>\n"
        f"{e('card', '💳')} Addresses: {cmds}, <code>/addrs</code>\n"
        f"{e('coin', '📈')} Trackers: <code>/price bitcoin</code>, <code>/ltcbal &lt;addr&gt;</code>, <code>/tx &lt;hash&gt;</code>\n"
        f"{e('pay', '🧾')} Admin DM Pay: <code>/pay 1 usdtbnb &lt;0xaddr&gt;</code> → <code>/confirm &lt;id&gt;</code>"
    )
    await update.message.reply_text(text, parse_mode="HTML")


async def addrs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lines = [f"{e('card', '💳')} <b>Saved Addresses</b>"]
    for k, (label, addr) in ADDRESSES.items():
        lines.append(f"• <code>/{k}</code> ({label}): <code>{addr}</code>")
    await reply_smart(update, "\n".join(lines))


async def addr_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cmd = update.message.text.lstrip("/").split()[0].split("@")[0].lower()
    if cmd in ADDRESSES:
        label, addr = ADDRESSES[cmd]
        await reply_smart(update, f"{e('card', '💳')} <b>{label}</b>\n<code>{addr}</code>")


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text(
            f"{e('warn', '⛔')} Use: <code>/price bitcoin</code>", parse_mode="HTML"
        )
    coin = context.args[0].lower()
    try:
        resp = requests.get(
            f"https://api.coingecko.com/api/v3/simple/price?ids={coin}&vs_currencies=usd,inr&include_24hr_change=true",
            timeout=10,
        )
        data = resp.json()
        if coin not in data:
            return await update.message.reply_text(
                f"{e('warn', '⛔')} Coin not found.", parse_mode="HTML"
            )
        d = data[coin]
        await update.message.reply_text(
            f"{e('coin', '📈')} <b>{coin.upper()}</b>: ${d['usd']:,.4f} | ₹{d['inr']:,.2f} ({d.get('usd_24h_change', 0):+.2f}%)",
            parse_mode="HTML",
        )
    except Exception as exc:
        await update.message.reply_text(
            f"{e('warn', '⛔')} Price error: <code>{exc}</code>", parse_mode="HTML"
        )


async def ltcbal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text(
            f"{e('warn', '⛔')} Use: <code>/ltcbal &lt;addr&gt;</code>", parse_mode="HTML"
        )
    try:
        r = requests.get(
            f"https://api.blockcypher.com/v1/ltc/main/addrs/{context.args[0]}/balance",
            timeout=10,
        ).json()
        if "balance" not in r:
            return await update.message.reply_text(
                f"{e('warn', '⛔')} Invalid LTC address or rate limit.", parse_mode="HTML"
            )
        await update.message.reply_text(
            f"{e('bal', '💎')} LTC Confirmed: <code>{r['balance']/1e8:.6f}</code>",
            parse_mode="HTML",
        )
    except Exception as exc:
        await update.message.reply_text(
            f"{e('warn', '⛔')} Balance error: <code>{exc}</code>", parse_mode="HTML"
        )


async def tx(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text(
            f"{e('warn', '⛔')} Use: <code>/tx &lt;hash&gt;</code>", parse_mode="HTML"
        )
    try:
        r = requests.get(
            f"https://api.blockcypher.com/v1/ltc/main/txs/{context.args[0]}",
            timeout=10,
        ).json()
        if "total" not in r:
            return await update.message.reply_text(
                f"{e('warn', '⛔')} TX not found.", parse_mode="HTML"
            )
        await update.message.reply_text(
            f"{e('tx', '🔎')} Confirmations: <code>{r.get('confirmations', 0)}</code> | Total: <code>{r['total']/1e8:.6f} LTC</code>",
            parse_mode="HTML",
        )
    except Exception as exc:
        await update.message.reply_text(
            f"{e('warn', '⛔')} TX error: <code>{exc}</code>", parse_mode="HTML"
        )


async def pay(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin_dm(update):
        return await update.message.reply_text(
            f"{e('warn', '⛔')} Admin DM only.", parse_mode="HTML"
        )
    if len(context.args) != 3:
        return await update.message.reply_text(
            "Use: <code>/pay 1 usdtbnb &lt;0xaddr&gt;</code>", parse_mode="HTML"
        )
    try:
        amt = float(context.args[0])
        if amt <= 0:
            raise ValueError()
    except ValueError:
        return await update.message.reply_text(
            f"{e('warn', '⛔')} Invalid amount.", parse_mode="HTML"
        )

    asset, to = context.args[1].lower(), context.args[2]
    if asset != "usdtbnb" or not Web3.is_address(to):
        return await update.message.reply_text(
            "Only <code>usdtbnb</code> with valid <code>0x</code> address is wired.",
            parse_mode="HTML",
        )

    oid = secrets.token_hex(3)
    PENDING[oid] = {
        "exp": time.time() + 120,
        "amt": amt,
        "to": Web3.to_checksum_address(to),
    }
    await update.message.reply_text(
        f"{e('pay', '🧾')} Staged <code>{oid}</code>: {amt} USDT → <code>{to}</code>\nSend <code>/confirm {oid}</code>",
        parse_mode="HTML",
    )


async def confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin_dm(update):
        return await update.message.reply_text(
            f"{e('warn', '⛔')} Admin DM only.", parse_mode="HTML"
        )
    if not context.args:
        return await update.message.reply_text(
            "Use: <code>/confirm &lt;id&gt;</code>", parse_mode="HTML"
        )

    job = PENDING.pop(context.args[0], None)
    if not job or time.time() > job["exp"]:
        return await update.message.reply_text(
            f"{e('warn', '⛔')} Expired or invalid ID.", parse_mode="HTML"
        )

    try:
        key = decrypt_key()
        w3 = Web3(Web3.HTTPProvider(BSC_RPC))
        acct = w3.eth.account.from_key(key)
        key = ""
        c = w3.eth.contract(address=USDT_BEP20, abi=ERC20_ABI)
        tx_obj = c.functions.transfer(job["to"], int(job["amt"] * 10**18)).build_transaction(
            {
                "from": acct.address,
                "nonce": w3.eth.get_transaction_count(acct.address),
                "gas": 85000,
                "gasPrice": w3.eth.gas_price,
                "chainId": 56,
            }
        )
        signed = w3.eth.account.sign_transaction(tx_obj, private_key=acct.key)
        raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
        tx_hash = w3.eth.send_raw_transaction(raw).hex()
        await update.message.reply_text(
            f"{e('ok', '✅')} Sent {job['amt']} USDT\nTX: <code>{tx_hash}</code>",
            parse_mode="HTML",
        )
    except Exception as exc:
        await update.message.reply_text(
            f"{e('warn', '⛔')} Payout failed: <code>{exc}</code>", parse_mode="HTML"
        )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("Missing BOT_TOKEN in environment variables.")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("addrs", addrs))
    app.add_handler(CommandHandler(list(ADDRESSES.keys()), addr_cmd))
    app.add_handler(CommandHandler("price", price))
    app.add_handler(CommandHandler("ltcbal", ltcbal))
    app.add_handler(CommandHandler("tx", tx))
    app.add_handler(CommandHandler("pay", pay))
    app.add_handler(CommandHandler("confirm", confirm))
    app.run_polling()


if __name__ == "__main__":
    main()
