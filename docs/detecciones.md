# Detecciones

La app de Splunk (`splunk/shadowai`) incluye nueve búsquedas. Cinco se programan como alertas y cuatro son informes para consultar a mano o desde el panel. Todas usan las macros `shadowai_dns` y `shadowai_dlp`, así que si los eventos van a otro índice solo hay que cambiar la macro `shadowai_index`.

Cada detección termina con una macro de filtro vacía (`sai_00X_..._filter`), siguiendo el mismo esquema que el contenido de detección publicado por Splunk. Sirve para excluir falsos positivos conocidos sin modificar la búsqueda.

| ID | Detección | Tipo | Frecuencia | Severidad | MITRE ATT&CK |
|---|---|---|---|---|---|
| SAI-001 | Inventario de servicios de IA | Informe | A demanda | Informativa | No aplica |
| SAI-002 | Uso de IA no autorizada | Alerta | Cada 15 min | Media | T1567 |
| SAI-003 | Uso de API de IA | Alerta | Cada hora | Media | T1567 |
| SAI-004 | Descarga de modelos de IA | Alerta | Cada hora | Media | T1105 |
| SAI-005 | Servicio de IA nuevo en la red | Alerta | Diaria, 08:00 | Baja | No aplica |
| SAI-006 | Uso de IA fuera de horario | Informe | A demanda | Baja | No aplica |
| SAI-007 | Datos sensibles enviados a un servicio de IA | Alerta | Cada 5 min | Alta | T1567 |
| SAI-008 | Resumen de la DLP por tipo de dato | Informe | A demanda | Informativa | No aplica |
| SAI-009 | Equipos con más riesgo | Informe | A demanda | Informativa | No aplica |

T1567 es *Exfiltration Over Web Service* (táctica Exfiltration): salida de datos a través de un servicio web legítimo, que es lo que ocurre cuando alguien sube información de la empresa a un chat de IA. T1105 es *Ingress Tool Transfer*: descarga de herramientas al equipo, en este caso modelos para ejecutar una IA en local.

## SAI-001 Inventario de servicios de IA

Lista los servicios de IA usados en la red con el número de equipos, el número de consultas y la última vez que se usaron. Es el punto de partida para escribir o revisar la política de uso: muestra qué herramientas necesita la gente de verdad.

## SAI-002 Uso de IA no autorizada

Salta cuando un equipo consulta un servicio que no está en `servicios_autorizados` de `config/politica.yaml`. La alerta se agrupa por equipo y servicio durante 4 horas para no repetir el mismo aviso.

Falsos positivos: páginas que cargan recursos de un dominio de IA sin que la persona use el servicio, y equipos de prueba o de seguridad.

Respuesta: comprobar en el inventario si es un uso puntual o habitual. Si es habitual, valorar con el área afectada si conviene autorizar el servicio o recordar la política y ofrecer la herramienta autorizada.

## SAI-003 Uso de API de IA

Salta con consultas a endpoints de API (`categoria: api`), que casi nunca vienen de una persona en el navegador. Suele tratarse de un script, una integración o un agente que alguien ha montado por su cuenta, con datos de la empresa y una clave de API que nadie gestiona.

Falsos positivos: integraciones aprobadas y equipos de desarrollo que trabajan con estas APIs. Se excluyen con la macro de filtro.

Respuesta: identificar el equipo con el procedimiento de `docs/privacidad.md`, averiguar qué proceso hace las llamadas y qué datos envía, y comprobar dónde está guardada la clave de API.

## SAI-004 Descarga de modelos de IA

Salta cuando un equipo accede a repositorios de modelos (`categoria: modelos`), como Hugging Face u Ollama. Indica que alguien está instalando una IA local, que no pasa por el proxy y puede procesar datos sin ningún control. Splunk publica una detección parecida, *Local LLM Framework DNS Query*, basada en los eventos DNS de Sysmon en el propio equipo.

Falsos positivos: personal de datos o de desarrollo que trabaja con modelos de forma autorizada.

Respuesta: confirmar con la persona responsable del equipo si la instalación está aprobada y, si no, revisar qué datos se han procesado con el modelo.

## SAI-005 Servicio de IA nuevo en la red

Avisa una vez al día de los servicios que aparecen por primera vez en los últimos 30 días. Ayuda a detectar herramientas nuevas antes de que se extiendan y a revisar si hay que añadirlas a la política.

## SAI-006 Uso de IA fuera de horario

Informe con el uso de IA entre las 20:00 y las 07:00 o en fin de semana. Un uso automatizado o fuera de lo normal se nota antes en estas franjas. No es una alerta porque el teletrabajo y los turnos generan muchos casos legítimos.

## SAI-007 Datos sensibles enviados a un servicio de IA

La detección más importante. Salta cuando la DLP encuentra en un envío a un servicio de IA alguno de estos datos: DNI, NIE, IBAN, número de tarjeta, clave de API, clave privada o una palabra clave de la política (por ejemplo, «confidencial»). El evento indica el tipo de dato y cuántas veces aparece, nunca el dato.

Falsos positivos: textos que mencionan una palabra clave sin ser confidenciales y números de prueba que superan la validación. Los detectores comprueban la letra del DNI, los dígitos de control del IBAN y el algoritmo de Luhn de las tarjetas para reducirlos.

Respuesta:

1. Ver el tipo de dato y si el envío se bloqueó o solo se detectó.
2. Si se envió (modo `monitor`) y el dato es personal o una credencial, tratarlo como un incidente: identificar el equipo, hablar con la persona y, si es una clave de API o una clave privada, revocarla y generar una nueva.
3. Si fue un dato personal de un cliente, valorar con el delegado de protección de datos si hay que notificar una brecha.
4. Si se bloqueó, informar a la persona de por qué y de qué herramienta puede usar.

## SAI-008 Resumen de la DLP por tipo de dato

Informe con los tipos de datos sensibles que salen hacia cada servicio. Sirve para ver tendencias y para decidir dónde reforzar la formación o la política.

## SAI-009 Equipos con más riesgo

Suma puntos por equipo: 10 por cada envío bloqueado, 8 por cada envío con datos sensibles, 3 por cada uso de API o descarga de modelos y 1 por cada consulta a un servicio no autorizado. Ordena los equipos para priorizar la revisión. Los pesos son orientativos y se pueden ajustar en la búsqueda.
