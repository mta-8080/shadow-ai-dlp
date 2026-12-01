# Instalación

El sensor se puede desplegar en un portátil o en una Raspberry Pi. En un portátil, todo corre en Docker y el portátil hace de sensor para sí mismo, que es lo más cómodo para probarlo o para un taller. En una Raspberry Pi, la Pi hace de sensor para todos los equipos de la red.

Splunk se instala aparte, en un portátil o servidor, porque no funciona en la Raspberry Pi.

## 1. Requisitos

- Docker y Docker Compose ([Docker Desktop](https://www.docker.com/products/docker-desktop/) en Windows y macOS)
- Git
- Para Splunk, 8 GB de RAM o más y unos 10 GB de disco libres

## 2. Arrancar el sensor

```bash
git clone https://github.com/mta-8080/shadow-ai-dlp.git
cd shadow-ai-dlp
make env          # crea .env con una clave de seudonimización aleatoria
# Edita .env y cambia PIHOLE_PASSWORD
make arrancar     # equivale a: docker compose up -d --build
make estado
```

Tienen que aparecer tres contenedores en marcha: `shadowai-pihole`, `shadowai-clasificador` y `shadowai-dlp`. Al cabo de un minuto, el clasificador y la DLP deben figurar como `healthy`.

Si no tienes `make` (por ejemplo, en Windows sin WSL), copia `.env.example` como `.env`, rellena `PIHOLE_PASSWORD` y `SEUDONIMO_CLAVE` a mano y usa `docker compose up -d --build`. `make ayuda` muestra el resto de atajos.

### Si el puerto 53 está ocupado (Linux)

Ubuntu y otras distribuciones usan `systemd-resolved`, que ocupa el puerto 53. Para liberarlo:

```bash
sudo sed -i 's/^#\?DNSStubListener=.*/DNSStubListener=no/' /etc/systemd/resolved.conf
sudo systemctl restart systemd-resolved
```

## 3. Apuntar el equipo al sensor DNS

El servidor DNS del equipo tiene que ser la IP del sensor: `127.0.0.1` si el sensor está en el mismo portátil, o la IP de la Raspberry Pi.

| Sistema | Dónde se cambia |
|---|---|
| Windows | Configuración > Red e Internet > (tu conexión) > Asignación de servidor DNS > Editar |
| macOS | Ajustes del Sistema > Red > (tu conexión) > Detalles > DNS |
| Linux | Configuración de red del escritorio, o `nmcli` |

Si el navegador tiene activado el DNS seguro (DNS sobre HTTPS), se salta Pi-hole y el equipo no aparece en los registros. Para las pruebas hay que desactivarlo:

- Chrome y Edge: Configuración > Privacidad y seguridad > Seguridad > Usar DNS seguro (desactivado)
- Firefox: Ajustes > Privacidad y seguridad > DNS sobre HTTPS (desactivado)

Para comprobar que funciona:

```bash
nslookup chatgpt.com 127.0.0.1
docker compose logs -f clasificador
```

## 4. Configurar el proxy DLP

1. Configura `127.0.0.1:8080` (o la IP de la Pi) como proxy HTTP y HTTPS, en el navegador o en el sistema.
2. Con el proxy activo, entra en http://mitm.it, descarga el certificado de tu sistema e instálalo.
   - Windows: en *Entidades de certificación raíz de confianza*.
   - macOS: ábrelo con Acceso a Llaveros y márcalo como *Confiar siempre*.
   - Firefox usa su propio almacén de certificados: Ajustes > Certificados > Importar.
3. Abre ChatGPT y escribe un prompt con la palabra «confidencial». Tiene que aparecer un evento en `datos/salida/dlp.jsonl`.

El proxy solo descifra el tráfico de los dominios que aparecen en `config/dominios_ia.yaml`. El resto, como la banca o el correo, pasa cifrado y sin inspeccionar.

Cuando termines las pruebas, quita el proxy y borra el certificado de mitmproxy del equipo.

## 5. Splunk

1. Descarga Splunk Enterprise desde splunk.com (hace falta una cuenta gratuita) e instálalo. La licencia de prueba dura 60 días y después pasa a Splunk Free, que no permite crear alertas.
2. Instala la app del proyecto, que crea el índice `shadowai` con 30 días de retención y añade las detecciones y el panel:
   - Con `make splunk-app` se genera `dist/shadowai.tgz`. En Splunk, ve a Apps > Manage Apps > Install app from file y súbelo.
   - También se puede copiar la carpeta `splunk/shadowai` en `$SPLUNK_HOME/etc/apps/`.
   - Reinicia Splunk cuando lo pida.
3. Activa HTTP Event Collector:
   - Settings > Data inputs > HTTP Event Collector > Global Settings > All Tokens: Enabled > Save
   - New Token > nombre `shadowai` > Next > índices permitidos: `shadowai`, índice por defecto: `shadowai` > Review > Submit
   - Copia el valor del token.
4. Añade en `.env`:
   ```
   HEC_URL=https://host.docker.internal:8088
   HEC_TOKEN=<el token>
   ```
5. Aplica los cambios con `docker compose up -d`.
6. En Splunk, abre la app Shadow AI. El panel aparece al entrar, y las detecciones están en el menú Detecciones.

Si Splunk está en otro equipo, pon su IP en `HEC_URL` y abre el puerto 8088 en su firewall. La lista de detecciones, con su explicación, está en [detecciones.md](detecciones.md).

## 6. Raspberry Pi

1. Graba Raspberry Pi OS Lite (64 bits) con Raspberry Pi Imager. En los ajustes del Imager, activa SSH y define usuario y contraseña.
2. Dale a la Pi una IP fija, en el router o con `nmtui`.
3. Instala Docker:
   ```bash
   curl -fsSL https://get.docker.com | sh
   sudo usermod -aG docker $USER   # cierra sesión y vuelve a entrar
   ```
4. Clona el repositorio en la Pi y sigue los pasos 2 a 5. En `HEC_URL`, pon la IP del equipo donde está Splunk.
5. Apunta a la IP de la Pi el DNS de los demás equipos, y también el proxy si quieres usar la DLP.

## Parar y limpiar

```bash
docker compose down          # para los contenedores
rm -rf datos/                # borra logs, eventos y la CA de mitmproxy
```
