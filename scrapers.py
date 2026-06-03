import asyncio
import logging
import re
import httpx
from bs4 import BeautifulSoup
from datetime import datetime

log = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

async def fetch(url, client, params=None):
    try:
        r = await client.get(url, headers=HEADERS, params=params, timeout=15)
        r.raise_for_status()
        return r.text
    except Exception as e:
        log.warning(f"Error fetching {url}: {e}")
        return None

# ---------------------------------------------------------------------------
# SNKRS / Nike Launch Calendar (public JSON API)
# ---------------------------------------------------------------------------
async def scrape_snkrs(client):
    drops = []
    url = "https://api.nike.com/launch/entries/v2?country=ES&language=es&upcoming=true"
    try:
        r = await client.get(url, headers=HEADERS, timeout=15)
        data = r.json()
        for entry in data.get("objects", [])[:20]:
            product = entry.get("productInfo", [{}])[0]
            name  = product.get("productContent", {}).get("fullTitle", "Sin nombre")
            price = product.get("currentPrice", "?")
            date  = entry.get("startEntryDate", "") or entry.get("stopEntryDate", "")
            etype = entry.get("entryType", "fcfs").lower()
            slug  = entry.get("id", "")
            link  = f"https://www.nike.com/es/launch/t/{slug}"
            drops.append({
                "store": "SNKRS ES",
                "name":  name,
                "price": f"{price}€" if str(price).isdigit() else str(price),
                "date":  date[:16].replace("T", " ") if date else "Por confirmar",
                "type":  "raffle" if "raffle" in etype or "draw" in etype else "fcfs",
                "link":  link,
            })
    except Exception as e:
        log.warning(f"SNKRS error: {e}")
    return drops

# ---------------------------------------------------------------------------
# adidas ES — página de lanzamientos
# ---------------------------------------------------------------------------
async def scrape_adidas(client):
    drops = []
    html = await fetch("https://www.adidas.es/hombre-zapatillas-nuevos-lanzamientos", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("[data-testid='product-card']") or soup.select(".product-card")
    for card in cards[:15]:
        name_el  = card.select_one("p.glass-product-card__name, [class*='name']")
        price_el = card.select_one("[class*='price']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        link  = "https://www.adidas.es" + link_el["href"] if link_el and link_el.get("href","").startswith("/") else (link_el["href"] if link_el else "")
        drops.append({
            "store": "adidas.es",
            "name":  name,
            "price": price,
            "date":  "Disponible ahora",
            "type":  "fcfs",
            "link":  link,
        })
    return drops

# ---------------------------------------------------------------------------
# END Clothing — release calendar (JSON feed)
# ---------------------------------------------------------------------------
async def scrape_end(client):
    drops = []
    url = "https://www.endclothing.com/es/launches"
    html = await fetch(url, client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("article.launch-product, [class*='launch']")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='title'], [class*='name']")
        date_el  = card.select_one("time, [class*='date']")
        price_el = card.select_one("[class*='price']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        date  = date_el.get_text(strip=True) if date_el else "Por confirmar"
        price = price_el.get_text(strip=True) if price_el else "?"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.endclothing.com" + href) if href.startswith("/") else href
        raw_text = card.get_text().lower()
        etype = "raffle" if "raffle" in raw_text else ("draw" if "draw" in raw_text else "fcfs")
        drops.append({
            "store": "END Clothing",
            "name":  name,
            "price": price,
            "date":  date,
            "type":  etype,
            "link":  link or "https://www.endclothing.com/es/launches",
        })
    return drops

# ---------------------------------------------------------------------------
# SNS — Sneakersnstuff
# ---------------------------------------------------------------------------
async def scrape_sns(client):
    drops = []
    html = await fetch("https://www.sneakersnstuff.com/es/page/launches", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select(".product-grid-item, [class*='product-card'], article")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='name'], [class*='title']")
        price_el = card.select_one("[class*='price']")
        date_el  = card.select_one("time, [class*='date'], [class*='time']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        date  = date_el.get_text(strip=True) if date_el else "Por confirmar"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.sneakersnstuff.com" + href) if href.startswith("/") else href
        raw_text = card.get_text().lower()
        etype = "raffle" if "raffle" in raw_text else "fcfs"
        drops.append({
            "store": "SNS",
            "name":  name,
            "price": price,
            "date":  date,
            "type":  etype,
            "link":  link or "https://www.sneakersnstuff.com/es/page/launches",
        })
    return drops

# ---------------------------------------------------------------------------
# Footlocker ES
# ---------------------------------------------------------------------------
async def scrape_footlocker(client):
    drops = []
    html = await fetch("https://www.footlocker.es/es/lanzamientos", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("[class*='ProductCard'], [class*='product-card'], article")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='name'], [class*='title']")
        price_el = card.select_one("[class*='price']")
        date_el  = card.select_one("time, [class*='date']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        date  = date_el.get_text(strip=True) if date_el else "Por confirmar"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.footlocker.es" + href) if href.startswith("/") else href
        raw_text = card.get_text().lower()
        etype = "raffle" if "raffle" in raw_text else ("draw" if "draw" in raw_text else "fcfs")
        drops.append({
            "store": "Footlocker ES",
            "name":  name,
            "price": price,
            "date":  date,
            "type":  etype,
            "link":  link or "https://www.footlocker.es/es/lanzamientos",
        })
    return drops

# ---------------------------------------------------------------------------
# size? ES
# ---------------------------------------------------------------------------
async def scrape_size(client):
    drops = []
    html = await fetch("https://www.size.es/lanzamientos", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("[class*='product'], article, [class*='launch']")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='name'], [class*='title']")
        price_el = card.select_one("[class*='price']")
        date_el  = card.select_one("time, [class*='date']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        date  = date_el.get_text(strip=True) if date_el else "Por confirmar"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.size.es" + href) if href.startswith("/") else href
        raw_text = card.get_text().lower()
        etype = "raffle" if "raffle" in raw_text else "fcfs"
        drops.append({
            "store": "size? ES",
            "name":  name,
            "price": price,
            "date":  date,
            "type":  etype,
            "link":  link or "https://www.size.es/lanzamientos",
        })
    return drops

# ---------------------------------------------------------------------------
# Orquestador
# ---------------------------------------------------------------------------
async def scrape_all():
    async with httpx.AsyncClient(follow_redirects=True) as client:
        results = await asyncio.gather(
            scrape_snkrs(client),
            scrape_adidas(client),
            scrape_end(client),
            scrape_sns(client),
            scrape_footlocker(client),
            scrape_size(client),
            return_exceptions=True,
        )
    drops = []
    for r in results:
        if isinstance(r, list):
            drops.extend(r)
        else:
            log.warning(f"Scraper error: {r}")
    log.info(f"Total drops encontrados: {len(drops)}")
    return drops
