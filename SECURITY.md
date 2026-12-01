# Seguridad

## Cómo informar de una vulnerabilidad

Si encuentras un fallo de seguridad en este proyecto, no abras una issue pública. Usa la opción *Report a vulnerability* de la pestaña Security del repositorio, que crea un aviso privado. Incluye los pasos para reproducirlo y la versión o el commit afectado.

## Recomendaciones de despliegue

Este sensor trata tráfico de red y es capaz de descifrar conexiones HTTPS, así que conviene desplegarlo con cuidado:

- No expongas los puertos 53 (DNS) y 8080 (proxy) a Internet. Deben ser accesibles solo desde la red que se quiere vigilar.
- La CA de mitmproxy se guarda en `datos/mitmproxy/`. Quien tenga esa clave puede suplantar cualquier web en los equipos que la hayan instalado: protege la carpeta, no la subas a ningún repositorio y genera una nueva si se filtra (basta con borrar la carpeta y reiniciar el contenedor).
- Retira el certificado de los equipos cuando dejen de usar el proxy.
- Usa una `SEUDONIMO_CLAVE` larga y aleatoria (`make env` la genera) y guárdala aparte. Sin ella no se pueden identificar los equipos.
- Usa una contraseña propia para el panel de Pi-hole y no lo publiques fuera de la red de gestión.
- Activa la verificación TLS hacia Splunk (`HEC_VERIFICAR_TLS=true`) cuando Splunk tenga un certificado válido.
