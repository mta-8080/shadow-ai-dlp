# Detección de fugas de datos a la IA con Raspberry Pi, mitmproxy DLP y Splunk

[![CI](https://github.com/mta-8080/shadow-ai-dlp/actions/workflows/ci.yml/badge.svg)](https://github.com/mta-8080/shadow-ai-dlp/actions/workflows/ci.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)

Sensor de red que muestra qué servicios de IA generativa se usan en una organización y avisa cuando alguien les envía datos sensibles, como un DNI, un IBAN, una clave de API o un documento marcado como confidencial. Se despliega con Docker en una Raspberry Pi o en cualquier equipo, envía los eventos a Splunk y está diseñado para recoger el mínimo de datos sobre las personas que usan la red.

## Qué problema resuelve

Mucha gente usa ChatGPT, Gemini, Claude o DeepSeek en el trabajo, a menudo con cuentas personales, y pega ahí contratos, código o datos de clientes. La organización no sabe qué herramientas se usan ni qué información sale de su red. Las soluciones comerciales (CASB, SSE o la DLP de un firewall) cubren este caso, pero son caras y difíciles de probar en un laboratorio.

## Cómo funciona

```
Equipos ──DNS──► Pi-hole ──log──► Clasificador ──┐
   │                                             ├──► Splunk (detecciones y panel)
   └──web──► Proxy DLP (mitmproxy) ──────────────┘
```

Pi-hole hace de servidor DNS y un clasificador en Python lee su log en tiempo real. De cada consulta solo se queda con las que van a servicios de IA del catálogo, las etiqueta según la política de uso y las envía a Splunk. Así se sabe qué servicios se usan y desde qué equipos, aunque no qué se les envía.

Para ver el contenido, los equipos usan un proxy con mitmproxy que descifra solo el tráfico hacia servicios de IA. Un complemento propio busca datos sensibles en los prompts y en los documentos de Office adjuntos, registra lo que encuentra y, si la política lo indica, bloquea el envío.

Hay más detalle en [docs/arquitectura.md](docs/arquitectura.md).

## Qué detecta

El catálogo (`config/dominios_ia.yaml`) clasifica los servicios en chat, API, asistentes de código, repositorios de modelos y buscadores con IA. La DLP reconoce estos datos:

| Dato | Cómo se valida |
|---|---|
| DNI y NIE | Letra de control |
| IBAN | Dígitos de control (módulo 97) |
| Tarjeta bancaria | Algoritmo de Luhn |
| Clave de API | Prefijo del proveedor (OpenAI, Anthropic, AWS, GitHub, Google, Slack) |
| Clave privada | Cabecera PEM |
| Palabras clave | Lista de la política, sin distinguir tildes ni mayúsculas |

La app de Splunk incluye nueve detecciones, entre ellas el uso de IA no autorizada, las llamadas a APIs de IA, la descarga de modelos y el envío de datos sensibles. Están documentadas en [docs/detecciones.md](docs/detecciones.md) con su correspondencia en MITRE ATT&CK, los falsos positivos y la respuesta recomendada.

## Privacidad

El clasificador descarta todas las consultas DNS que no son de servicios de IA, así que no queda registro de qué otras webs visita cada equipo. Los equipos aparecen con un seudónimo calculado con HMAC y nunca se guarda su IP.

El proxy deja pasar cifrado el resto del tráfico (banca, correo, salud) sin inspeccionarlo. Cuando encuentra un dato sensible, registra el tipo de dato y cuántas veces aparece, pero no el dato. Splunk borra los eventos a los 30 días.

Las decisiones de diseño y el marco legal en España están en [docs/privacidad.md](docs/privacidad.md).

## Puesta en marcha

Requisitos: Docker con Docker Compose y, para la parte de análisis, Splunk Enterprise.

```bash
git clone https://github.com/mta-8080/shadow-ai-dlp.git
cd shadow-ai-dlp
make env          # crea .env; después cambia PIHOLE_PASSWORD
make arrancar
make simular      # consultas DNS de prueba
cat datos/salida/dns.jsonl
```

La guía completa, con la configuración del DNS, el proxy, el certificado, la app de Splunk y la Raspberry Pi, está en [docs/instalacion.md](docs/instalacion.md). Para usarlo como práctica en grupo, ver [docs/taller.md](docs/taller.md).

## Estructura

```
├── clasificador/        Clasificador DNS
├── dlp/                 Detectores y complemento para mitmproxy
├── comun/               Catálogo, seudonimización y envío a Splunk
├── config/              Catálogo de servicios de IA y política de uso
├── splunk/shadowai/     App de Splunk: índice, macros, detecciones y panel
├── datos-prueba/        Documentos ficticios para probar la DLP
├── scripts/             Utilidades de prueba
├── tests/               Pruebas automáticas
└── docs/                Instalación, arquitectura, detecciones, taller y privacidad
```

## Desarrollo

```bash
pip install -r requirements-dev.txt
make pruebas      # pytest
make lint         # ruff
```

Las pruebas no necesitan Docker ni Splunk. Cubren el clasificador, los detectores, el envío a Splunk con un servidor HEC simulado, la validación de la configuración y la coherencia de la app de Splunk. GitHub Actions las ejecuta en cada cambio y además construye las imágenes de Docker.

## Limitaciones

El sensor DNS no ve el contenido de lo que se envía. Tampoco ve los equipos que usan DNS sobre HTTPS, una VPN o datos móviles.

Para que la DLP funcione hay que instalar un certificado en cada equipo, y algunas aplicaciones de escritorio no lo aceptan. Los PDF y las imágenes no se analizan. Cuando la DLP bloquea un envío en una aplicación web como ChatGPT, el usuario suele ver un error genérico de la aplicación en lugar de la página explicativa. Los detectores se basan en patrones y validaciones, así que no reconocen datos sensibles sin formato fijo, como un nombre o una dirección.

## Proyectos relacionados

- [Microsoft Presidio](https://github.com/microsoft/presidio): biblioteca para detectar y anonimizar datos personales, con reconocedores por país (incluido el NIF español) y modelos de lenguaje. Es más completa que los detectores de este proyecto, pero también mucho más pesada para una Raspberry Pi.
- [LLM Guard](https://github.com/protectai/llm-guard): escáneres de entrada y salida para aplicaciones que llaman a modelos de IA (anonimización, secretos, inyección de prompts). Protege una aplicación propia; este proyecto vigila el uso que hacen las personas desde el navegador.
- [PasteGuard](https://github.com/sgasser/pasteguard): proxy local que enmascara datos personales y secretos antes de enviarlos a OpenAI, Anthropic o Gemini y los restaura en la respuesta.
- [AgentSonar](https://github.com/knostic/agentsonar): detecta agentes de IA en el equipo a partir del tráfico de red y de qué proceso se conecta a cada dominio.
- [Local LLM Framework DNS Query](https://research.splunk.com/endpoint/d7ceffc5-a45e-412b-b9fa-2ba27c284503/): detección de Splunk Security Content que busca, en los eventos DNS de Sysmon, consultas a servicios de IA y repositorios de modelos.

## Uso responsable

Es una herramienta para laboratorios y formación. En una empresa, este tipo de control necesita una política de uso acordada con la representación de los trabajadores y comunicada a la plantilla antes de activarlo (art. 87 de la LOPDGDD). Las pruebas deben hacerse siempre con datos ficticios. Las recomendaciones para desplegarlo de forma segura están en [SECURITY.md](SECURITY.md).

## Autor

Adrián Martínez Tager · [LinkedIn](https://www.linkedin.com/in/adrián-martínez-tager-)

Licencia [MIT](LICENSE).
