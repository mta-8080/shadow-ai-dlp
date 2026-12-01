# Arquitectura

```mermaid
flowchart LR
    subgraph Equipos["Equipos de la oficina"]
        E1[Portátil 1]
        E2[Portátil 2]
    end

    subgraph Sensor["Sensor (Raspberry Pi o portátil)"]
        PH[Pi-hole<br/>DNS]
        CL[Clasificador<br/>Python]
        DLP[Proxy DLP<br/>mitmproxy]
    end

    SP[(Splunk<br/>índice shadowai)]
    IA[Servicios de IA<br/>ChatGPT, Claude...]

    E1 & E2 -- consultas DNS --> PH
    PH -- log de consultas --> CL
    CL -- "solo dominios de IA<br/>(equipo seudonimizado)" --> SP
    E1 & E2 -- tráfico web --> DLP
    DLP -- "descifra solo dominios de IA" --> IA
    DLP -- "tipo de dato detectado<br/>(nunca el contenido)" --> SP
```

## Las dos partes del sensor

| Parte | Pregunta que responde | Cómo | Qué no ve |
|---|---|---|---|
| Visibilidad (DNS) | ¿Qué IA se usa y desde qué equipos? | Pi-hole registra las consultas; el clasificador se queda solo con las de IA | Qué se envía. Equipos con DoH, VPN o datos móviles |
| Contenido (DLP) | ¿Salen datos sensibles hacia la IA? | mitmproxy descifra solo el tráfico de IA y busca DNI, NIE, IBAN, tarjetas, claves de API, claves privadas y palabras clave | PDF, imágenes, apps que no aceptan el certificado |

## Eventos que llegan a Splunk

Cada consulta a un servicio de IA genera un evento `shadowai:dns`:

```json
{
  "equipo": "eq-3f9a1c2b7d4e",
  "dominio": "chatgpt.com",
  "servicio": "chatgpt",
  "servicio_nombre": "ChatGPT",
  "categoria": "chat",
  "autorizado": false,
  "riesgo": true,
  "tipo_consulta": "A"
}
```

Cada envío con datos sensibles genera un evento `shadowai:dlp`:

```json
{
  "equipo": "eq-3f9a1c2b7d4e",
  "servicio": "chatgpt",
  "dominio": "chatgpt.com",
  "metodo": "POST",
  "bytes": 18234,
  "accion": "bloqueado",
  "tipos": ["dni", "palabra_clave"],
  "detecciones": {"dni": 1, "palabra_clave": 3},
  "total_detecciones": 4
}
```

## Equivalencia en una empresa

| En el laboratorio | En una empresa |
|---|---|
| Pi-hole en una Raspberry Pi | DNS corporativo o filtro DNS del firewall (p. ej., FortiGate DNS Filter) |
| mitmproxy con un complemento propio | Inspección SSL + DLP del firewall, CASB o SSE |
| Lista de dominios propia | Categoría de IA generativa que mantiene el fabricante del firewall |
| Splunk en un portátil | SIEM corporativo |
| Seudónimo con HMAC | Integración con el directorio, con acceso restringido |

## Componentes

| Componente | Fichero | Función |
|---|---|---|
| Catálogo | `config/dominios_ia.yaml` | Servicios de IA, categoría y dominios de cada uno |
| Política | `config/politica.yaml` | Servicios autorizados, categorías de riesgo y modo de la DLP |
| Clasificador | `clasificador/clasificador.py` | Lee el log de Pi-hole en tiempo real, descarta lo que no es IA, seudonimiza y envía |
| Detectores | `dlp/detectores.py` | Extrae el texto de prompts, formularios y documentos de Office y busca datos sensibles |
| Complemento DLP | `dlp/dlp_addon.py` | Integra los detectores en mitmproxy y bloquea en modo `bloqueo` |
| Envío | `comun/envio.py` | Manda los eventos a Splunk por HEC, o a ficheros JSONL si no hay Splunk |
| App de Splunk | `splunk/shadowai/` | Índice, macros, detecciones y panel |
