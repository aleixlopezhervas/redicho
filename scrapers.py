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
    url = "https://www.nike.com/es/launch"
    html = await fetch(url, client)
    if not html:
        return drops
    
    soup = BeautifulSoup(html, "html.parser")
    
    # Buscar todos los enlaces de lanzamientos
    links = soup.select("a[href*='/launch/t/']")
    
    for link in links[:20]:
        try:
            href = link.get("href", "")
            if not href:
                continue
            
            full_link = ("https://www.nike.com" + href) if href.startswith("/") else href
            
            # Scrapear la página del producto para obtener detalles
            product_html = await fetch(full_link, client)
            if not product_html:
                continue
            
            product_soup = BeautifulSoup(product_html, "html.parser")
            
            # Obtener nombre desde el título de la página
            title_el = product_soup.select_one("title")
            title_text = title_el.get_text() if title_el else ""
            # Formato: "Fecha de lanzamiento de las Mind001 Flyknit "Hyper Royal" (IR2175-400). Nike SNKRS"
            if "de las " in title_text:
                name = title_text.split("de las ")[1].split(" (")[0].strip().replace('"', '')
            else:
                name_el = product_soup.select_one("h1, [class*='title']")
                name = name_el.get_text(strip=True) if name_el else "Sin nombre"
            
            # Obtener precio y fecha desde el contenido
            page_text = product_soup.get_text()
            
            # Buscar precio con patrón: número,número€ o número.número€
            price = "?"
            price_match = re.search(r'(\d{1,3}[.,]\d{2})\s*€', page_text)
            if price_match:
                price = price_match.group(1) + '€'
            
            # Buscar fecha y hora: "Disponible el d/m a las hh:mm"
            date = "Por confirmar"
            date_match = re.search(r'Disponible el (\d{1,2})/(\d{1,2}) a las (\d{1,2}):(\d{2})', page_text)
            if date_match:
                day, month, hour, minute = date_match.groups()
                date = f"Disponible el {day}/{month} a las {hour}:{minute}"
            
            # Obtener imagen
            image_url = ""
            img_el = product_soup.select_one("img[src*='image'], img[alt], img[class*='product']")
            if img_el:
                img_src = img_el.get("src", "")
                if img_src:
                    if not img_src.startswith("http"):
                        image_url = ("https://www.nike.com" + img_src) if img_src.startswith("/") else img_src
                    else:
                        image_url = img_src
            
            # Detectar si es raffle
            page_text_lower = page_text.lower()
            etype = "raffle" if "raffle" in page_text_lower or "sorteo" in page_text_lower else "fcfs"
            
            if name and name != "Sin nombre" and len(name) > 2:
                drops.append({
                    "store": "SNKRS ES",
                    "name":  name,
                    "price": price,
                    "date":  date,
                    "type":  etype,
                    "link":  full_link,
                    "image": image_url,
                })
        except Exception as e:
            log.debug(f"Error parsing SNKRS drop: {e}")
            continue
    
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
# Sivas Descalzo — lanzamientos
# ---------------------------------------------------------------------------
async def scrape_sivasdescalzo(client):
    drops = []
    html = await fetch("https://www.sivasdescalzo.com/releases", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("[class*='product'], [class*='release'], article")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='name'], [class*='title']")
        price_el = card.select_one("[class*='price']")
        date_el  = card.select_one("time, [class*='date'], [class*='release']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        date  = date_el.get_text(strip=True) if date_el else "Por confirmar"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.sivasdescalzo.com" + href) if href.startswith("/") else href
        raw_text = card.get_text().lower()
        etype = "raffle" if "raffle" in raw_text else "fcfs"
        drops.append({
            "store": "Sivas Descalzo",
            "name":  name,
            "price": price,
            "date":  date,
            "type":  etype,
            "link":  link or "https://www.sivasdescalzo.com/releases",
        })
    return drops

# ---------------------------------------------------------------------------
# BSTN — releases
# ---------------------------------------------------------------------------
async def scrape_bstn(client):
    drops = []
    url = "https://www.bstn.com/eu_es/men/upcoming/footwear?categories=Men~Upcoming~Footwear"
    html = await fetch(url, client)
    if not html:
        return drops
    
    try:
        import json as json_lib
        
        # Extraer JSON de __NEXT_DATA__
        idx = html.find('__NEXT_DATA__" type="application/json">')
        if idx < 0:
            idx = html.find('__NEXT_DATA__')
        
        if idx > -1:
            start = html.find('{', idx)
            end = html.find('</script>', start)
            
            if start > -1 and end > start:
                json_str = html[start:end].strip()
                
                try:
                    data = json_lib.loads(json_str)
                    
                    # Navegar la estructura
                    props = data.get('props', {}).get('pageProps', {})
                    serverState = props.get('serverState', {})
                    initialResults = serverState.get('initialResults', {})
                    magento = initialResults.get('magento2_eu_products', {})
                    results = magento.get('results', [])
                    
                    # Los productos están en los hits de Algolia
                    for result in results:
                        if 'hits' in result:
                            hits = result['hits']
                            
                            for hit in hits[:30]:
                                try:
                                    name = hit.get('name', '')
                                    if not name:
                                        continue
                                    
                                    # Filtrar solo zapatillas (excluir ropa, accesorios, etc.)
                                    categories = hit.get('categories', {})
                                    cat_str = str(categories).lower()
                                    type_id = str(hit.get('type_id', '')).lower()
                                    product_type = str(hit.get('product_type', '')).lower()
                                    sneaker_keywords = ['footwear', 'shoes', 'sneakers', 'zapatillas', 'calzado']
                                    clothing_keywords = ['apparel', 'clothing', 'ropa', 'accessories', 'accesorios', 'cap', 'hat', 'bag', 'jacket', 'hoodie', 'tee', 'shirt', 'pants', 'shorts', 'socks']
                                    is_sneaker = any(k in cat_str or k in product_type for k in sneaker_keywords)
                                    is_clothing = any(k in cat_str or k in product_type or k in name.lower() for k in clothing_keywords)
                                    if is_clothing and not is_sneaker:
                                        continue
                                    
                                    # Obtener precio
                                    price = '?'
                                    price_data = hit.get('price', {})
                                    if isinstance(price_data, dict) and 'EUR' in price_data:
                                        eur_price = price_data['EUR']
                                        if isinstance(eur_price, dict):
                                            price = eur_price.get('default_formated', str(eur_price.get('default', '?')))
                                        else:
                                            price = str(eur_price)
                                    
                                    # Obtener fecha
                                    date = hit.get('release_date', 'Por confirmar')
                                    date = str(date) if date else 'Por confirmar'
                                    
                                    # Obtener URL
                                    product_url = hit.get('url', '')
                                    if product_url:
                                        if not product_url.startswith('http'):
                                            product_url = "https://www.bstn.com/eu_es/products/" + product_url
                                    else:
                                        product_url = url
                                    
                                    # Obtener imagen
                                    image_url = hit.get('image', hit.get('image_url', ''))
                                    if image_url and not image_url.startswith('http'):
                                        image_url = "https:" + image_url if image_url.startswith("//") else image_url
                                    
                                    # Tipo
                                    etype = "raffle" if "raffle" in str(name).lower() or "raffle" in str(date).lower() else "fcfs"
                                    
                                    drops.append({
                                        "store": "BSTN Store",
                                        "name": name,
                                        "price": price.replace('\xa0', ' '),
                                        "date": date,
                                        "type": etype,
                                        "link": product_url,
                                        "image": image_url,
                                    })
                                except Exception as e:
                                    log.debug(f"Error parsing BSTN hit: {e}")
                                    continue
                    
                except json_lib.JSONDecodeError as e:
                    log.debug(f"Error decodificando JSON BSTN: {e}")
                    
    except Exception as e:
        log.debug(f"Error en scraper BSTN: {e}")
    
    return drops

# ---------------------------------------------------------------------------
# Foot District — releases
# ---------------------------------------------------------------------------
async def scrape_footdistrict(client):
    drops = []
    html = await fetch("https://www.footdistrict.com/releases", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("[class*='product'], [class*='release'], article")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='name'], [class*='title']")
        price_el = card.select_one("[class*='price']")
        date_el  = card.select_one("time, [class*='date'], [class*='release']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        date  = date_el.get_text(strip=True) if date_el else "Por confirmar"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.footdistrict.com" + href) if href.startswith("/") else href
        raw_text = card.get_text().lower()
        etype = "raffle" if "raffle" in raw_text else "fcfs"
        drops.append({
            "store": "Foot District",
            "name":  name,
            "price": price,
            "date":  date,
            "type":  etype,
            "link":  link or "https://www.footdistrict.com/releases",
        })
    return drops

# ---------------------------------------------------------------------------
# JD Sports ES
# ---------------------------------------------------------------------------
async def scrape_jd_sports(client):
    drops = []
    html = await fetch("https://www.jdsports.es/hombre/nuevos-lanzamientos", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("[class*='product'], article, [class*='tile']")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='name'], [class*='title']")
        price_el = card.select_one("[class*='price']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.jdsports.es" + href) if href.startswith("/") else href
        drops.append({
            "store": "JD Sports ES",
            "name":  name,
            "price": price,
            "date":  "Disponible ahora",
            "type":  "fcfs",
            "link":  link or "https://www.jdsports.es/hombre/nuevos-lanzamientos",
        })
    return drops

# ---------------------------------------------------------------------------
# Foot Patrol
# ---------------------------------------------------------------------------
async def scrape_foot_patrol(client):
    drops = []
    html = await fetch("https://www.footpatrol.com/releases", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("[class*='product'], [class*='release'], article")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='name'], [class*='title']")
        price_el = card.select_one("[class*='price']")
        date_el  = card.select_one("time, [class*='date'], [class*='release']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        date  = date_el.get_text(strip=True) if date_el else "Por confirmar"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.footpatrol.com" + href) if href.startswith("/") else href
        raw_text = card.get_text().lower()
        etype = "raffle" if "raffle" in raw_text else "fcfs"
        drops.append({
            "store": "Foot Patrol",
            "name":  name,
            "price": price,
            "date":  date,
            "type":  etype,
            "link":  link or "https://www.footpatrol.com/releases",
        })
    return drops

# ---------------------------------------------------------------------------
# Hanon — releases
# ---------------------------------------------------------------------------
async def scrape_hanon(client):
    drops = []
    html = await fetch("https://www.hanon-shop.com/collections/upcoming", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("[class*='product'], article, [class*='item']")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='name'], [class*='title']")
        price_el = card.select_one("[class*='price']")
        date_el  = card.select_one("time, [class*='date'], [class*='release']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        date  = date_el.get_text(strip=True) if date_el else "Por confirmar"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.hanon-shop.com" + href) if href.startswith("/") else href
        drops.append({
            "store": "Hanon",
            "name":  name,
            "price": price,
            "date":  date,
            "type":  "fcfs",
            "link":  link or "https://www.hanon-shop.com/collections/upcoming",
        })
    return drops

# ---------------------------------------------------------------------------
# Packer Shoes — releases
# ---------------------------------------------------------------------------
async def scrape_packer(client):
    drops = []
    html = await fetch("https://www.packershoes.com/releases", client)
    if not html:
        return drops
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("[class*='product'], [class*='release'], article")
    for card in cards[:15]:
        name_el  = card.select_one("h2, h3, [class*='name'], [class*='title']")
        price_el = card.select_one("[class*='price']")
        date_el  = card.select_one("time, [class*='date'], [class*='release']")
        link_el  = card.select_one("a")
        if not name_el:
            continue
        name  = name_el.get_text(strip=True)
        price = price_el.get_text(strip=True) if price_el else "?"
        date  = date_el.get_text(strip=True) if date_el else "Por confirmar"
        href  = link_el["href"] if link_el else ""
        link  = ("https://www.packershoes.com" + href) if href.startswith("/") else href
        raw_text = card.get_text().lower()
        etype = "raffle" if "raffle" in raw_text else "fcfs"
        drops.append({
            "store": "Packer Shoes",
            "name":  name,
            "price": price,
            "date":  date,
            "type":  etype,
            "link":  link or "https://www.packershoes.com/releases",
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
            scrape_sivasdescalzo(client),
            scrape_bstn(client),
            scrape_footdistrict(client),
            scrape_jd_sports(client),
            scrape_foot_patrol(client),
            scrape_hanon(client),
            scrape_packer(client),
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
