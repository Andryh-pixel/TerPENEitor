import asyncio
import ftplib
import os

import discord
import yt_dlp

import config.bot_config as bot_config
import config.ftp_config as ftp_config
from config.bot_config import DIRECTORIO_BASE, RUTA_FFMPEG
from config.logger import registrar_error
from modules.youtube import construir_ydl_opts

cola = []
loop_activo = False
pausado = False

#guarda la canción que está sonando ahora mismo.
# El reproductor la saca de la cola al empezar 
cancion_actual = None

#canciones que ya terminaron. La playlist las conserva visibles
# para que las filas no se reordenen y el resaltado pueda bajar poco a poco.
historial = []
MAX_HISTORIAL = 100


def agregar_a_cola(url, titulo, artista=None, duracion=None, caratula=None):
    """CAMBIO GUI: única forma de encolar canciones.
    Normaliza todos los elementos de la cola con las mismas claves para que
    la playlist del GUI pueda mostrar título, artista y duración sin importar
    el comando de Discord que los haya agregado. La duración va en segundos.
    `caratula` es la URL de la miniatura (opcional) que usa el carrusel.
    """
    cola.append({
        'url': url,
        'title': titulo,
        'artist': artista,
        'duration': duracion,
        # AGREGADO: portada de la canción para el carrusel de la Home.
        'thumbnail': caratula,
    })


def limpiar_todo():
    #CAMBIO GUI: vacía la cola por completo y deja la playlist en blanco.
    global cancion_actual, pausado
    cola.clear()
    historial.clear()
    cancion_actual = None
    pausado = False


# -------- control de reproducción compartido con la GUI --------

def _voice_client():
    #se usa el hilo del bot para que sea seguro llamar a vc.stop() desde la GUI
    if not bot_config.bot:
        return None
    return next(iter(bot_config.bot.voice_clients), None)


async def saltar_cancion_actual(vc=None):
    #Skip compartido: lo usan /skip de Discord y el botón de la GUI
    vc = vc or _voice_client()
    if vc and (vc.is_playing() or vc.is_paused()):
        vc.stop()
        return True
    return False


async def pausar_reproduccion():
    #Pausa la canción actual sin perder la cola ni el historial
    global pausado
    vc = _voice_client()
    if vc and vc.is_playing():
        vc.pause()
        pausado = True
        return True
    return False


async def reanudar_reproduccion():
    #Reanuda la canción actual si estaba pausada
    global pausado
    vc = _voice_client()
    if vc and vc.is_paused():
        vc.resume()
        pausado = False
        return True
    return False


async def reproducir_anterior():
    #Función interna (no visible en Discord) para el botón anterior
    #Inserta la canción anterior al frente de la cola, devuelve la actual a la
    #cola y reutiliza el mismo skip que /skip para que empiece a sonar
    vc = _voice_client()
    if not vc or not (vc.is_playing() or vc.is_paused()) or cancion_actual is None:
        return False

    if historial:
        anterior = historial.pop()

        # La canción actual vuelve a la cola para sonar después de la anterior.
        if not any(c is cancion_actual for c in cola):
            cola.insert(0, cancion_actual)

        # La anterior se coloca al frente y el skip compartido la reproduce.
        if anterior is not cancion_actual:
            cola.insert(0, anterior)
    else:
        # Sin historial: reiniciar la canción actual.
        if not any(c is cancion_actual for c in cola):
            cola.insert(0, cancion_actual)

    return await saltar_cancion_actual(vc)


def _saltar_cancion(cola_local, cancion):
    #Elimina de la cola la canción que acaba de fallar para no reintentarla
    try:
        cola_local.remove(cancion)
    except ValueError:
        pass

class ContextoSlash:
    def __init__(self, interaccion):
        self.interaccion = interaccion
        self.bot = interaccion.client
        self.servidor = interaccion.guild
        self.canal = interaccion.channel
        self.autor = interaccion.user

    @property
    def voice_client(self):
        return self.servidor.voice_client

    async def send(self, contenido):
        await self.canal.send(contenido)

async def intentar_reproducir(vc, interaction):
    if not vc.is_playing():
        await reproducir_siguiente(ContextoSlash(interaction))
        return True
    return False

async def reproducir_siguiente(contexto):
    # CAMBIO GUI: también se actualiza la canción actual que muestra el GUI.
    # -------- CAMBIO DE LÓGICA: se incluye pausado para reiniciarlo --------
    global loop_activo, cancion_actual, pausado

    if len(cola) == 0:
        # CAMBIO GUI: sin cola se limpia también el historial: la playlist
        # vuelve a quedar vacía en lugar de dejar canciones viejas.
        cancion_actual = None
        historial.clear()
        # -------- sin canción no queda pausa pendiente --------
        pausado = False
        if contexto.voice_client:
            await contexto.voice_client.disconnect()
            await contexto.send("Cola vacía, desconectando del canal de voz.")
        return

    # CAMBIO GUI: con loop la misma canción se repite; solo se pasa al
    # historial cuando de verdad cambia la canción.
    siguiente = cola[0] if loop_activo else cola.pop(0)

    # -------- no duplicar en historial si la actual vuelve a la cola --------
    # Al usar "anterior", la canción actual se inserta de nuevo en la cola para
    # sonar después. En ese caso no debe añadirse también al historial.
    if (
        cancion_actual is not None
        and cancion_actual is not siguiente
        and not any(c is cancion_actual for c in cola)
    ):
        historial.append(cancion_actual)
        if len(historial) > MAX_HISTORIAL:
            historial.pop(0)

    # CAMBIO GUI: esta es la canción que la playlist muestra como "sonando".
    cancion_actual = siguiente
    # --------  cada canción nueva arranca sin pausa --------
    pausado = False
    url_original = siguiente['url']
    titulo = siguiente['title']

    stream_url = None
    headers = {}
    es_archivo_local = False

    if url_original.startswith("ftp://"):
        try:
            safe_title = "".join([c for c in titulo if c.isalnum() or c in (' ', '.', '_')]).strip()
            local_path = os.path.join(DIRECTORIO_BASE, f"temp_{safe_title}")
            
            def descargar():
                with ftplib.FTP() as ftp:
                    ftp.connect(ftp_config.FTP_HOST, int(ftp_config.FTP_PORT) if ftp_config.FTP_PORT else 21, timeout=10)
                    ftp.login(ftp_config.FTP_USER, ftp_config.FTP_PASS)
                    if ftp_config.FTP_DIR:
                        ftp.cwd(ftp_config.FTP_DIR)
                    with open(local_path, 'wb') as f:
                        ftp.retrbinary(f"RETR {titulo}", f.write)
            
            await contexto.bot.loop.run_in_executor(None, descargar)
            stream_url = local_path
            es_archivo_local = True
        except Exception as e:
            registrar_error(f"Descarga FTP fallida: {titulo}", exc=e)
            await contexto.send(f"No se pudo descargar **{titulo}**. Saltando.")
            _saltar_cancion(cola, siguiente)
            contexto.bot.loop.create_task(reproducir_siguiente(contexto))
            return

    elif any(x in url_original for x in ["youtube.com", "youtu.be", "soundcloud.com"]):
        try:
            info = await asyncio.get_event_loop().run_in_executor(
                None, lambda: yt_dlp.YoutubeDL(construir_ydl_opts()).extract_info(url_original, download=False)
            )
            stream_url = info.get('url')
            headers = info.get('http_headers', {})
            if not stream_url and 'entries' in info:
                stream_url = info['entries'][0].get('url')
            
            if not stream_url:
                raise RuntimeError("yt-dlp no devolvió ninguna URL de stream")
        except Exception as e:
            registrar_error(f"Extracción de stream fallida: {titulo} ({url_original})", exc=e)
            await contexto.send(f"Error al extraer stream para **{titulo}**. Saltando.")
            _saltar_cancion(cola, siguiente)
            contexto.bot.loop.create_task(reproducir_siguiente(contexto))
            return
    else:
        stream_url = url_original

    vc = contexto.voice_client
    if not vc: return

    def after(error):
        if error:
            # Solo al fallar se retira de la cola; un final normal con loop
            # activo debe conservarla para repetirla.
            registrar_error(f"Reproducción interrumpida: {titulo}", exc=error)
            _saltar_cancion(cola, siguiente)
        if es_archivo_local and os.path.exists(stream_url):
            try: os.remove(stream_url)
            except: pass
        contexto.bot.loop.create_task(reproducir_siguiente(contexto))

    before_options = ""
    if stream_url.startswith("http"):
        # FFmpeg exige que CADA header termine con un salto CRLF real.
        # (Antes se pasaban como texto literal "\\r\\n" y el servidor
        # respondía 403 por headers malformados.)
        header_str = "".join([f"{k}: {v}\r\n" for k, v in headers.items()])
        before_options = f'-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 -headers "{header_str}"'

    if not os.path.exists(RUTA_FFMPEG):
        registrar_error(f"CRÍTICO: FFmpeg no encontrado en {RUTA_FFMPEG}")
        await contexto.send("FFmpeg no está disponible. No se puede reproducir.")
        return

    try:
        vc.play(discord.FFmpegPCMAudio(stream_url, executable=RUTA_FFMPEG, before_options=before_options, options='-vn'), after=after)
        await contexto.send(f"Reproduciendo: **{titulo}**")
    except Exception as e:
        registrar_error(f"No se pudo iniciar FFmpeg para: {titulo}", exc=e)
        _saltar_cancion(cola, siguiente)
        contexto.bot.loop.create_task(reproducir_siguiente(contexto))