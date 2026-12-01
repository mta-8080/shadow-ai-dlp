# Taller práctico

Guía para hacer el laboratorio en grupo. Dura unos 35 minutos y tiene dos partes: en la primera, todo el grupo usa un único sensor; en la segunda, cada participante monta el suyo.

## Antes de empezar

Explica al grupo qué se va a registrar: solo las consultas a servicios de IA, con los equipos seudonimizados. En las pruebas se usan únicamente los documentos de `datos-prueba/`, que son ficticios. Cada participante necesita Docker instalado y una copia de este repositorio.

## Parte A: el grupo como una empresa (15 min)

1. Quien dirige el taller arranca el sensor en la Raspberry Pi y proyecta el panel de Splunk.
2. Cada participante pone la IP de la Pi como servidor DNS de su portátil y desactiva el DNS seguro del navegador.
3. Durante cinco minutos, cada uno usa con normalidad dos o tres servicios de IA.
4. El inventario se va llenando en el panel. Se comenta qué servicio es el más usado y si alguien ha usado una API o ha descargado un modelo.

## Parte B: un sensor por persona (20 min)

1. Copiar `.env.example` como `.env` y rellenar las dos claves.
2. Arrancar el sensor con `docker compose up -d --build`.
3. Poner `127.0.0.1` como DNS del portátil y `127.0.0.1:8080` como proxy, e instalar el certificado desde http://mitm.it.
4. Abrir un servicio de IA y pegar el texto de `datos-prueba/contrato_ficticio.txt`. Después, repetir con `datos-prueba/prompt_con_claves.txt`, que contiene claves de API falsas.
5. Buscar el evento en `datos/salida/dlp.jsonl`, o en Splunk si está configurado.
6. Cambiar a `modo: bloqueo` en `config/politica.yaml`, reiniciar con `docker compose restart dlp` y repetir el envío.
7. Como reto final, escribir en Splunk una búsqueda que muestre qué servicio recibe más datos sensibles.

## Cierre

Con el DNS seguro del navegador activado de nuevo, el equipo deja de aparecer en el panel. Es una buena forma de abrir la discusión sobre los límites de la detección por DNS.

Al terminar, cada participante quita el proxy, borra el certificado de mitmproxy de su equipo y para el sensor con `docker compose down`.
