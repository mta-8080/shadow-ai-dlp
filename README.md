# Detección de fugas de datos a la IA con Raspberry Pi, mitmproxy DLP y Splunk

Este laboratorio muestra qué servicios de IA generativa se usan en una red y avisa cuando alguien les envía datos sensibles, como un DNI, un IBAN, un número de tarjeta o un documento marcado como confidencial. Está pensado para que un equipo de seguridad (SOC) lo despliegue en minutos con herramientas abiertas, y respeta la privacidad de las personas que usan la red.

## Qué problema resuelve

Mucha gente usa ChatGPT, Gemini, Claude o DeepSeek en el trabajo, a menudo con cuentas personales, y pega ahí contratos, código o datos de clientes. La empresa no sabe qué herramientas se usan ni qué información sale de su red. Las soluciones comerciales (CASB, SSE o la DLP de un firewall) cubren este caso, pero son caras y difíciles de probar en un laboratorio.

## Cómo funciona

```
Equipos ──DNS──► Pi-hole ──log──► Clasificador ──┐
   │                                             ├──► Splunk (inventario, alertas, panel)
   └──web──► Proxy DLP (mitmproxy) ──────────────┘
```

El sistema tiene dos partes. La primera es un sensor DNS: Pi-hole registra las consultas de los equipos y un clasificador en Python se queda con las que van a servicios de IA. Con eso se sabe qué servicios se usan y desde qué equipos, aunque no qué se les envía.

La segunda es un proxy con mitmproxy que descifra solo el tráfico hacia servicios de IA y busca datos sensibles en los prompts y en los documentos adjuntos. Las dos partes envían sus eventos a Splunk, donde están las búsquedas, las alertas y el panel.

Hay más detalle en [docs/arquitectura.md](docs/arquitectura.md).

## Privacidad

El clasificador descarta todas las consultas DNS que no son de servicios de IA, así que no queda registro de qué otras webs visita cada equipo. Los equipos aparecen con un seudónimo calculado con HMAC y nunca se guarda su IP.

El proxy deja pasar cifrado el resto del tráfico (banca, correo, salud) sin inspeccionarlo. Cuando encuentra un dato sensible, registra el tipo de dato y cuántas veces aparece, pero no el dato. Splunk borra los eventos a los 30 días.

Las decisiones de diseño y el marco legal están en [docs/privacidad.md](docs/privacidad.md).

## Puesta en marcha

```bash
cp .env.example .env        # rellena PIHOLE_PASSWORD y SEUDONIMO_CLAVE
docker compose up -d --build
./scripts/simular_uso.sh
cat datos/salida/dns.jsonl
```

La guía completa, con la configuración del DNS, el proxy, el certificado, Splunk y la Raspberry Pi, está en [docs/instalacion.md](docs/instalacion.md). Para usarlo como práctica en grupo, ver [docs/taller.md](docs/taller.md).

## Estructura

```
├── clasificador/        Clasificador DNS (Python)
├── dlp/                 Complemento DLP para mitmproxy y detectores
├── comun/               Catálogo, seudonimización y envío a Splunk
├── config/              Catálogo de servicios de IA y política de uso
├── splunk/              Índice, búsquedas y panel
├── datos-prueba/        Documentos ficticios para probar la DLP
├── scripts/             Utilidades de prueba
├── tests/               Pruebas automáticas (pytest)
└── docs/                Instalación, arquitectura, taller y privacidad
```

## Pruebas

```bash
pip install -r clasificador/requirements.txt pytest
pytest
```

## Limitaciones

El sensor DNS no ve el contenido de lo que se envía. Tampoco ve los equipos que usan DNS sobre HTTPS, una VPN o datos móviles.

Para que la DLP funcione hay que instalar un certificado en cada equipo, y algunas aplicaciones de escritorio no lo aceptan. Los PDF y las imágenes no se analizan. Cuando la DLP bloquea un envío en una aplicación web como ChatGPT, el usuario suele ver un error genérico de la aplicación en lugar de la página explicativa.

## Uso responsable

Es una herramienta para laboratorios y formación. En una empresa, este tipo de control necesita una política de uso acordada con la representación de los trabajadores y comunicada a la plantilla antes de activarlo (art. 87 de la LOPDGDD). Las pruebas deben hacerse siempre con datos ficticios.

## Autor

Adrián Martínez Tager · [LinkedIn](https://www.linkedin.com/in/adrián-martínez-tager-)

Licencia [MIT](LICENSE).
