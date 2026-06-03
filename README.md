# Sneaker Drop Monitor Bot

Bot de Telegram que monitorea drops de sneakers en múltiples tiendas autorizadas cada minuto.

## Características

✅ **Búsqueda cada 1 minuto** - Monitoreo en tiempo real  
✅ **Filtro automático de 7 días** - Solo notifica drops que se activan en menos de 7 días  
✅ **13 tiendas monitoreadas** - SNKRS, adidas, END, SNS, Footlocker, size?, Sivas Descalzo, BSTN, Foot District, JD Sports, Foot Patrol, Hanon, Packer Shoes  
✅ **Links directos** - Cada notificación incluye el link al drop  
✅ **Detección de raffles** - Identifica automáticamente raffles y FCFs  

## Instalación

### 1. Crear un virtual environment
```bash
python -m venv .venv
.venv\Scripts\activate
```

### 2. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 3. Configurar variables de entorno
Crea un archivo `.env` en la raíz del proyecto:

```
TELEGRAM_TOKEN=tu_token_aqui
TELEGRAM_CHAT_ID=tu_chat_id_aqui
CHECK_INTERVAL_MINUTES=1
```

### 4. Ejecutar el bot
```bash
python bot.py
```

## Cómo obtener el TOKEN y CHAT_ID

### TOKEN de Telegram
1. Abre @BotFather en Telegram
2. Usa `/newbot` para crear un nuevo bot
3. Copia el token que te proporciona

### CHAT_ID
1. Abre @userinfobot en Telegram
2. Te mostrará tu ID de usuario
3. Inicia una conversación con tu nuevo bot
4. Usa tu ID de usuario como CHAT_ID

## Configuración avanzada

### Cambiar intervalo de búsqueda
Edita el `.env`:
```
CHECK_INTERVAL_MINUTES=5  # Buscar cada 5 minutos
```

### Cambiar umbral de días
Abre `bot.py` y modifica:
```python
DAYS_THRESHOLD = 7  # Cambiar a X días
```

## Tiendas monitoreadas

1. **SNKRS ES** - Nike SNKRS España
2. **adidas.es** - Adidas España
3. **END Clothing** - END Clothing
4. **SNS** - Sneakersnstuff
5. **Footlocker ES** - Footlocker España
6. **size? ES** - size? España
7. **Sivas Descalzo** - Sivas Descalzo
8. **BSTN Store** - BSTN
9. **Foot District** - Foot District
10. **JD Sports ES** - JD Sports España
11. **Foot Patrol** - Foot Patrol
12. **Hanon** - Hanon
13. **Packer Shoes** - Packer Shoes

## Estructura del proyecto

```
redicho/
├── bot.py              # Bot principal
├── scrapers.py         # Scrapers de cada tienda
├── requirements.txt    # Dependencias
├── .env               # Variables de entorno (no incluir en git)
├── seen_drops.json    # Drops ya notificados
└── bot.log            # Logs del bot
```

## Logs

El bot guarda logs en `bot.log` con todos los eventos:
- Búsquedas realizadas
- Drops encontrados
- Drops notificados
- Errores

## Notas

- Los drops se marcan como "vistos" en `seen_drops.json` para evitar notificaciones duplicadas
- El bot solo notifica drops con fecha de salida en los próximos 7 días
- Las notificaciones incluyen: nombre, tienda, fecha, precio y tipo (raffle/fcfs)

