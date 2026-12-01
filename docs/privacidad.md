# Privacidad desde el diseño

Un sistema que vigila el tráfico de una red puede acabar sabiendo mucho de las personas que la usan. Este documento explica qué hace el proyecto para recoger solo lo necesario y qué tendría que hacer una empresa antes de usar algo parecido. No es asesoramiento jurídico; en una empresa, la decisión final corresponde al delegado de protección de datos y al equipo legal.

## Medidas incluidas en el código

| Medida | Dónde | Efecto |
|---|---|---|
| Solo se registran consultas a servicios de IA | `clasificador/clasificador.py` | No queda registro de qué otras webs visita cada equipo |
| Equipos seudonimizados con HMAC-SHA256 | `comun/seudonimo.py` | Se pueden agrupar los eventos de un equipo sin saber cuál es |
| El proxy solo descifra los dominios de IA | `dlp/dlp_addon.py` (`allow_hosts`) | La banca, el correo o las webs de salud no se inspeccionan |
| La DLP registra el tipo de dato, no el dato | `dlp/detectores.py` | No se crea una segunda copia de la información sensible |
| Retención de 30 días | `splunk/shadowai/default/indexes.conf` | Los eventos no se guardan más tiempo del necesario |

## Marco legal en España

El artículo 87 de la LOPDGDD reconoce a los trabajadores el derecho a la intimidad en el uso de los dispositivos digitales que les da la empresa. La empresa puede controlar ese uso, pero antes tiene que fijar unos criterios de utilización, y la representación de los trabajadores tiene que participar en su elaboración.

La sentencia Bărbulescu del Tribunal Europeo de Derechos Humanos (2017) añade que hay que informar al trabajador de antemano del alcance y la naturaleza del control. Los tribunales españoles aplican además el juicio de proporcionalidad: la medida tiene que servir para el fin que persigue (idoneidad), no puede haber otra menos intrusiva igual de eficaz (necesidad) y los beneficios tienen que compensar la intromisión (proporcionalidad en sentido estricto).

El RGPD exige recoger solo los datos necesarios (art. 5, minimización) y tener en cuenta la protección de datos desde el diseño del sistema (art. 25).

## Plantilla de política de uso de IA

Una política de este tipo debería responder, como mínimo, a estas preguntas:

- Qué herramientas de IA están autorizadas y para qué tareas.
- Qué información no se puede introducir nunca en una IA externa: datos personales de clientes, contratos, código fuente, credenciales.
- Qué controles técnicos hay, qué registran y durante cuánto tiempo.
- A quién se puede consultar en caso de duda.

En este proyecto, la política técnica está en `config/politica.yaml`.

## Evaluación de impacto simplificada

| Aspecto | Respuesta |
|---|---|
| Finalidad | Conocer qué servicios de IA se usan y evitar que salgan datos sensibles de la empresa |
| Datos que se tratan | Dominio de IA consultado, seudónimo del equipo, servicio, hora y, en la DLP, tipo y número de datos sensibles detectados |
| Datos que no se tratan | IP real, otras webs visitadas, contenido de los prompts y de los documentos, datos sensibles detectados |
| Riesgo principal | Que el sistema se use para vigilar a personas concretas en lugar de proteger la información |
| Medidas | Seudonimización, filtrado por dominios de IA, retención corta y procedimiento controlado para identificar un equipo |
| Alternativa menos intrusiva | Bloquear todos los servicios de IA. Se descarta porque impide un uso legítimo y empuja a usar el móvil personal |

## Procedimiento para identificar un equipo

Solo se identifica un equipo cuando hay un incidente confirmado, por ejemplo una fuga de datos de un cliente detectada por la DLP. La persona responsable de seguridad, con la autorización que fije la política, usa la clave de seudonimización y la lista de IPs de la red para encontrar el equipo. Cada identificación queda anotada (fecha, motivo y quién la hizo) y se informa a la persona afectada.
