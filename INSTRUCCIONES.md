# 👟 Sneaker Drop Monitor — Guía de instalación

## Paso 1 — Crear el bot de Telegram (2 minutos)

1. Abre Telegram y busca **@BotFather**
2. Escribe `/newbot`
3. Ponle un nombre, por ejemplo: `Mi Sneaker Monitor`
4. Ponle un username, por ejemplo: `misneakerbot`
5. BotFather te dará un **token**, algo así:
   ```
   123456789:AAxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```
   Guárdalo, lo necesitarás.

6. Ahora busca **@userinfobot** en Telegram y escríbele cualquier cosa.
   Te responderá con tu **Chat ID** (un número). Guárdalo también.


## Paso 2 — Contratar un VPS barato

Recomendación: **Hetzner Cloud** (https://www.hetzner.com/cloud)
- Plan CX11: ~4€/mes, más que suficiente
- Sistema operativo: **Ubuntu 22.04**

Alternativa gratuita: **Railway** (https://railway.app) — tiene tier gratuito con limitaciones.


## Paso 3 — Conectarte al VPS e instalar Docker

Conéctate por SSH (te dan los datos al crear el servidor):

```bash
ssh root@IP_DE_TU_VPS
```

Instala Docker:

```bash
curl -fsSL https://get.docker.com | sh
apt install docker-compose -y
```


## Paso 4 — Subir el bot al servidor

En tu ordenador, desde la carpeta del proyecto:

```bash
scp -r sneaker-bot/ root@IP_DE_TU_VPS:/root/
```

O si tienes git, sube el proyecto a GitHub y haz `git clone` en el servidor.


## Paso 5 — Configurar las variables de entorno

En el servidor:

```bash
cd /root/sneaker-bot
cp .env.example .env
nano .env
```

Rellena con tus datos:

```
TELEGRAM_TOKEN=123456789:AAxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TELEGRAM_CHAT_ID=123456789
CHECK_INTERVAL_MINUTES=30
```

Guarda con `Ctrl+O`, sal con `Ctrl+X`.


## Paso 6 — Arrancar el bot

```bash
docker-compose up -d --build
```

¡Listo! El bot arrancará y te mandará un mensaje de confirmación a Telegram.


## Comandos útiles

```bash
# Ver logs en tiempo real
docker-compose logs -f

# Parar el bot
docker-compose down

# Reiniciar
docker-compose restart

# Ver si está corriendo
docker-compose ps
```


## ¿Cómo funciona?

- Cada 30 minutos (configurable) el bot visita las 6 tiendas.
- Si encuentra un drop que no había visto antes, te manda un mensaje a Telegram.
- Guarda un registro de lo ya enviado para no repetirse.
- Si el servidor se reinicia, Docker lo levanta automáticamente (`restart: unless-stopped`).


## Tiendas monitorizadas

| Tienda        | URL                              | Método  |
|---------------|----------------------------------|---------|
| SNKRS ES      | nike.com/es/launch               | API     |
| adidas.es     | adidas.es/nuevos-lanzamientos    | Scraping|
| END Clothing  | endclothing.com/es/launches      | Scraping|
| SNS           | sneakersnstuff.com/es/launches   | Scraping|
| Footlocker ES | footlocker.es/es/lanzamientos    | Scraping|
| size? ES      | size.es/lanzamientos             | Scraping|


## Solución de problemas

**El bot no manda mensajes:**
- Verifica el token y el chat ID en el archivo `.env`
- Comprueba los logs: `docker-compose logs -f`

**Errores de scraping en alguna tienda:**
- Las webs cambian su HTML con frecuencia. Es normal que algún scraper falle puntualmente.
- El bot seguirá funcionando con las demás tiendas.
- SNKRS funciona vía API oficial y es el más estable.
