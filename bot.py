import asyncio
import logging
import os
import json
import hashlib
import re
from datetime import datetime
from dotenv import load_dotenv
from telegram import Bot
from telegram.constants import ParseMode
from scrapers import scrape_all

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler("bot.log")]
)
log = logging.getLogger(__name__)

TOKEN      = os.environ["TELEGRAM_TOKEN"]
CHAT_ID    = os.environ["TELEGRAM_CHAT_ID"]
INTERVAL   = int(os.getenv("CHECK_INTERVAL_MINUTES", "1"))
SEEN_FILE  = "seen_drops.json"
DAYS_THRESHOLD = 7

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

def is_drop_within_threshold(drop):
    """Verifica si el drop se activa en menos de DAYS_THRESHOLD días"""
    date_str = drop.get('date', '').strip()
    if not date_str or 'Por confirmar' in date_str:
        return False
    
    try:
        drop_date = None
        clean_date = date_str
        
        # Primero remover sufijos que no necesitamos (CEST, UTC, etc)
        clean_date = re.sub(r'\s*(a las|CEST|CES|UTC).*$', '', clean_date).strip()
        
        # Manejar formato de BSTN: "4. Jun  9:00" (después de remover CEST)
        if re.search(r'\d{1,2}\.\s+[A-Za-z]+', clean_date):
            match = re.search(r'(\d{1,2})\.\s+([A-Za-z]+)', clean_date)
            if match:
                day, month_str = match.groups()
                months = {
                    'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6,
                    'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12,
                }
                month = months.get(month_str, None)
                if month:
                    clean_date = f"{day}/{month}/2026"
        
        # Manejar formato especial de Nike: "Disponible el 5/6 a las 7:00"
        if 'Disponible el' in clean_date:
            match = re.search(r'Disponible el (\d{1,2})/(\d{1,2})(?:\s+a las\s+(\d{1,2}:\d{2}))?', clean_date)
            if match:
                day, month, hour = match.groups()
                clean_date = f"{day}/{month}/2026 {hour}" if hour else f"{day}/{month}/2026"
        
        # Limpiar la fecha (remover espacios extra, T de ISO)
        if 'T' in clean_date:
            clean_date = clean_date.split('T')[0]
        clean_date = clean_date.strip()
        
        # Formatos a intentar (ordenados por probabilidad)
        formats = [
            '%d/%m/%Y %H:%M',   # 05/06/2026 07:00
            '%d/%m/%Y',         # 05/06/2026
            '%Y-%m-%d %H:%M',   # 2026-06-05 07:00
            '%Y-%m-%d',         # 2026-06-05
            '%d/%m/%y',         # 05/06/26
            '%d.%m.%Y',         # 05.06.2026
            '%d-%m-%Y',         # 05-06-2026
        ]

        for fmt in formats:
            try:
                drop_date = datetime.strptime(clean_date, fmt)
                break
            except ValueError:
                continue
        
        if not drop_date:
            log.debug(f"No se pudo parsear la fecha: '{date_str}' -> '{clean_date}'")
            return False
        
        # Calcular diferencia de días
        days_until = (drop_date.date() - datetime.now().date()).days
        is_within = 0 <= days_until <= DAYS_THRESHOLD
        
        if is_within:
            log.info(f"[ALERT] Drop dentro del umbral: {drop['name'][:50]} - {drop['store']} (en {days_until} dias)")
        
        return is_within
        
    except Exception as e:
        log.warning(f"Error parsing date '{date_str}': {e}")
        return False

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
        # Filtrar solo drops dentro del umbral de 7 días
        if not is_drop_within_threshold(drop):
            continue
        
        did = drop_id(drop)
        if did not in seen:
            new_drops.append((did, drop))

    if not new_drops:
        log.info("Sin novedades.")
        return seen

    log.info(f"{len(new_drops)} nuevo(s) drop(s) encontrado(s).")
    for did, drop in new_drops:
        try:
            message_text = format_message(drop)
            image_url = drop.get('image', '')
            
            # Intentar enviar con foto si existe
            if image_url:
                try:
                    await bot.send_photo(
                        chat_id=CHAT_ID,
                        photo=image_url,
                        caption=message_text,
                        parse_mode=ParseMode.MARKDOWN,
                    )
                    seen.add(did)
                    log.info(f"[ENVIADO CON FOTO] {drop['name'][:40]}")
                except Exception as e:
                    log.debug(f"Foto falló ({type(e).__name__}), enviando solo texto...")
                    # Si falla la foto, enviar sin foto
                    await bot.send_message(
                        chat_id=CHAT_ID,
                        text=message_text,
                        parse_mode=ParseMode.MARKDOWN,
                        disable_web_page_preview=False,
                    )
                    seen.add(did)
                    log.info(f"[ENVIADO SIN FOTO] {drop['name'][:40]}")
            else:
                # Sin imagen, enviar solo texto
                await bot.send_message(
                    chat_id=CHAT_ID,
                    text=message_text,
                    parse_mode=ParseMode.MARKDOWN,
                    disable_web_page_preview=False,
                )
                seen.add(did)
                log.info(f"[ENVIADO] {drop['name'][:40]}")
            
            await asyncio.sleep(0.5)
        except Exception as e:
            log.error(f"Error fatal enviando {drop.get('name', 'unknown')}: {e}")
            continue

    save_seen(seen)
    return seen

async def main():
    bot = Bot(token=TOKEN)
    me = await bot.get_me()
    log.info(f"Bot iniciado: @{me.username}")

    await bot.send_message(
        chat_id=CHAT_ID,
        text="👟 *Sneaker Drop Monitor arrancado*\nBuscando raffles y drops cada "
             f"{INTERVAL} minuto(s) en: SNKRS, adidas, END, SNS, Footlocker, size?, "
             "Sivas Descalzo, BSTN, Foot District, JD Sports, Foot Patrol, Hanon, Packer Shoes",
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
