import asyncio
import logging
import os
import json
import hashlib
from datetime import datetime
from telegram import Bot
from telegram.constants import ParseMode
from scrapers import scrape_all

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler("bot.log")]
)
log = logging.getLogger(__name__)

TOKEN      = os.environ["TELEGRAM_TOKEN"]
CHAT_ID    = os.environ["TELEGRAM_CHAT_ID"]
INTERVAL   = int(os.getenv("CHECK_INTERVAL_MINUTES", "30"))
SEEN_FILE  = "seen_drops.json"

def load_seen():
    try:
        with open(SEEN_FILE) as f:
            return set(json.load(f))
    except FileNotFoundError:
        return set()

def save_seen(seen):
    with open(SEEN_FILE, "w") as f:
        json.dump(list(seen), f)

def drop_id(drop):
    key = f"{drop['store']}|{drop['name']}|{drop.get('date','')}"
    return hashlib.md5(key.encode()).hexdigest()

def format_message(drop):
    type_icons = {"raffle": "🎟", "fcfs": "⚡", "draw": "🎲"}
    icon = type_icons.get(drop.get("type", ""), "👟")
    lines = [
        f"{icon} *{drop['name']}*",
        f"🏪 {drop['store']}",
        f"📅 {drop.get('date', 'Fecha por confirmar')}",
        f"💰 {drop.get('price', 'Precio por confirmar')}",
        f"📋 Tipo: `{drop.get('type','?').upper()}`",
    ]
    if drop.get("link"):
        lines.append(f"🔗 [Ver drop]({drop['link']})")
    return "\n".join(lines)

async def check_and_notify(bot, seen):
    log.info("Buscando nuevos drops...")
    drops = await scrape_all()
    new_drops = []
    for drop in drops:
        did = drop_id(drop)
        if did not in seen:
            new_drops.append((did, drop))

    if not new_drops:
        log.info("Sin novedades.")
        return seen

    log.info(f"{len(new_drops)} nuevo(s) drop(s) encontrado(s).")
    for did, drop in new_drops:
        try:
            await bot.send_message(
                chat_id=CHAT_ID,
                text=format_message(drop),
                parse_mode=ParseMode.MARKDOWN,
                disable_web_page_preview=False,
            )
            seen.add(did)
            await asyncio.sleep(1)
        except Exception as e:
            log.error(f"Error enviando mensaje: {e}")

    save_seen(seen)
    return seen

async def main():
    bot = Bot(token=TOKEN)
    me = await bot.get_me()
    log.info(f"Bot iniciado: @{me.username}")

    await bot.send_message(
        chat_id=CHAT_ID,
        text="👟 *Sneaker Drop Monitor arrancado*\nBuscando raffles y drops cada "
             f"{INTERVAL} minutos en: SNKRS, adidas, END, SNS, Footlocker, size?",
        parse_mode=ParseMode.MARKDOWN,
    )

    seen = load_seen()
    while True:
        try:
            seen = await check_and_notify(bot, seen)
        except Exception as e:
            log.error(f"Error en ciclo principal: {e}")
        log.info(f"Próxima comprobación en {INTERVAL} minutos.")
        await asyncio.sleep(INTERVAL * 60)

if __name__ == "__main__":
    asyncio.run(main())
