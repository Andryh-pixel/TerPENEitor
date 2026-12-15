import asyncio

import flet as ft

import config.bot_config as bot_config
import modules.player as player
from config.logger import registrar_error
from modules.componets import colors
from modules.cover_caratulas import CoverCarousel, caratula_de
from modules.player_home import PlayerHome
from modules.playlist_home import PlaylistHome

# CAMBIO GUI: contador de generación para detener el bucle de refresco
# cuando el usuario cambia a otra vista (FTP, Config, etc.).
_generacion = 0


def detener_refresco():
    """CAMBIO GUI: invalida el bucle de refresco de la vista Home actual."""
    global _generacion
    _generacion += 1


def _formatear_duracion(segundos):
    """CAMBIO GUI: segundos de yt-dlp -> texto 'm:ss' (o '--:--' si falta)."""
    if not segundos:
        return "--:--"
    segundos = int(segundos)
    return f"{segundos // 60}:{segundos % 60:02d}"


def _fila(cancion, sonando=False):
    """CAMBIO GUI: normaliza un elemento de la cola a lo que pinta la playlist."""
    return {
        "titulo": cancion.get("title", "Sin título"),
        "artista": cancion.get("artist") or "—",
        "duracion": _formatear_duracion(cancion.get("duration")),
        "sonando": sonando,
    }


def _canciones_desde_cola():
    """CAMBIO GUI: arma la lista visible a partir de la cola real del bot."""
    canciones = []

    # CAMBIO GUI: primero las ya reproducidas. Así las filas mantienen su
    # orden y el resaltado baja de una en una en vez de saltar al principio.
    canciones.extend(_fila(c) for c in list(player.historial))

    # La canción que está sonando se muestra resaltada.
    if player.cancion_actual:
        canciones.append(_fila(player.cancion_actual, sonando=True))

    # Se copia la cola para no leerla mientras el hilo del bot la modifica.
    pendientes = list(player.cola)

    # CAMBIO GUI: con loop activo la canción actual permanece en la cola;
    # se quita de los pendientes para no mostrarla dos veces.
    if pendientes and pendientes[0] is player.cancion_actual:
        pendientes = pendientes[1:]

    canciones.extend(_fila(c) for c in pendientes)

    return canciones


# -------- carrusel de carátulas de la parte superior --------
# Ventana móvil: 5 posiciones hacia atrás + 5 hacia delante, de las que solo
# se pintan 2 + 1 + 2. Al avanzar la reproducción la ventana se corre sola,
# de modo que las carátulas van entrando de 3 en 3 sin cargar todo el historial.
MAX_ATRAS = 5
MAX_ADELANTE = 5


def _portadas_carrusel():
    """Devuelve (carátulas, índice central) para el carrusel de la Home."""
    anteriores = list(player.historial)[-MAX_ATRAS:]

    posteriores = list(player.cola)
    # Con loop activo la canción actual sigue en la cola; no se duplica.
    if posteriores and posteriores[0] is player.cancion_actual:
        posteriores = posteriores[1:]
    posteriores = posteriores[:MAX_ADELANTE]

    portadas = [caratula_de(c) for c in anteriores]
    indice = len(portadas)

    if player.cancion_actual:
        portadas.append(caratula_de(player.cancion_actual))

    portadas.extend(caratula_de(c) for c in posteriores)

    if not portadas:
        return [], 0

    return portadas, min(indice, len(portadas) - 1)


# -------- BLOQUE NUEVO: puente entre la GUI de Flet y el loop del bot --------
def _ejecutar_en_bot(fabrica_corutina):
    """Programa una corutina de reproducción en el loop del bot.

    La GUI de Flet corre en otro hilo/loop; tocar voice_client directamente
    desde aquí no es seguro.
    """
    bot = bot_config.bot
    if (
        not bot
        or bot.loop is None
        or bot.loop.is_closed()
        or not bot.loop.is_running()
    ):
        return
    try:
        asyncio.run_coroutine_threadsafe(fabrica_corutina(), bot.loop)
    except RuntimeError:
        # El loop se cerró entre la comprobación y la llamada.
        pass


def home(page):
    global _generacion

    # ALEATORIO
    def alternar_aleatorio(e):
        print("Aleatorio:", e.control._activo)

    # FAVORITO
    def alternar_favorito(e):
        print("Favorito:", e.control._activo)

    # -------- CAMBIO DE LÓGICA: pausa/reanudar real desde la GUI --------
    def alternar_reproduccion(e):
        if e.control._activo:
            _ejecutar_en_bot(player.reanudar_reproduccion)
        else:
            _ejecutar_en_bot(player.pausar_reproduccion)

    # -------- CAMBIO DE LÓGICA: función interna de canción anterior --------
    def cancion_anterior(e):
        _ejecutar_en_bot(player.reproducir_anterior)

    # -------- CAMBIO DE LÓGICA: skip compartido con /skip de Discord --------
    def siguiente_cancion(e):
        _ejecutar_en_bot(player.saltar_cancion_actual)

    barra = PlayerHome(
        on_aleatorio=alternar_aleatorio,
        on_anterior=cancion_anterior,
        on_play=alternar_reproduccion,
        on_siguiente=siguiente_cancion,
        on_favorito=alternar_favorito,
    )

    # la playlist ya no usa canciones de prueba, lee la cola real.
    playlist = PlaylistHome(canciones=_canciones_desde_cola())

    # -------- carrusel de carátulas sobre la playlist --------
    portadas, indice_portada = _portadas_carrusel()

    carrusel = CoverCarousel(
        caratulas=portadas,
        indice_actual=indice_portada,
        escala=0.72,
    )

    def actualizar_flechas():
        boton_portada_izquierda.disabled = not carrusel.puede_anterior()
        boton_portada_derecha.disabled = not carrusel.puede_siguiente()
        try:
            boton_portada_izquierda.update()
            boton_portada_derecha.update()
        except RuntimeError:
            # La vista ya no está montada.
            pass

    def portada_anterior(e):
        carrusel.mover(-1)
        actualizar_flechas()

    def portada_siguiente(e):
        carrusel.mover(1)
        actualizar_flechas()

    boton_portada_izquierda = ft.IconButton(
        icon=ft.Icons.CHEVRON_LEFT,
        icon_size=26,
        icon_color=colors.WHITE,
        bgcolor="#22FFFFFF",
        tooltip="Carátula anterior",
        disabled=not carrusel.puede_anterior(),
        on_click=portada_anterior,
    )

    boton_portada_derecha = ft.IconButton(
        icon=ft.Icons.CHEVRON_RIGHT,
        icon_size=26,
        icon_color=colors.WHITE,
        bgcolor="#22FFFFFF",
        tooltip="Carátula siguiente",
        disabled=not carrusel.puede_siguiente(),
        on_click=portada_siguiente,
    )

    # cada Home nuevo invalida el bucle de refresco anterior.
    _generacion += 1
    mi_generacion = _generacion

    async def refrescar_playlist():
        """CAMBIO GUI: actualiza la playlist cada segundo si la cola cambió."""
        firma = None
        # AGREGADO: el índice central forma parte de la firma. Sin él, al cambiar
        # de canción la ventana de portadas puede ser la misma lista y el
        # carrusel no se repintaba (se quedaba centrado en la anterior).
        firma_portadas = (tuple(portadas), indice_portada)

        while mi_generacion == _generacion:
            await asyncio.sleep(1)

            if mi_generacion != _generacion:
                return

            # AGREGADO: si un refresco de UI falla (p. ej. controles "frozen" de
            # Flet 1.0.5), se detiene el bucle en vez de tumbar la sesión y
            # congelar la GUI.
            try:
                nuevas = _canciones_desde_cola()
                nueva_firma = tuple(
                    (c["titulo"], c["artista"], c["duracion"], c["sonando"])
                    for c in nuevas
                )

                if nueva_firma != firma:
                    firma = nueva_firma
                    playlist.actualizar(nuevas)

                # ---- carátulas: solo se rehacen cuando cambia la ventana ----
                nuevas_portadas, nuevo_indice = _portadas_carrusel()
                firma_nueva = (tuple(nuevas_portadas), nuevo_indice)

                if firma_nueva != firma_portadas:
                    firma_portadas = firma_nueva
                    carrusel.actualizar(
                        caratulas=nuevas_portadas,
                        indice_actual=nuevo_indice,
                    )
                    actualizar_flechas()

                # ---- sincronizar icono play/pausa con el bot ----
                barra.boton_play.establecer_activo(
                    player.cancion_actual is not None and not player.pausado
                )
            except RuntimeError as e:
                registrar_error("Refresco de Home detenido", exc=e)
                return

    page.run_task(refrescar_playlist)

    return ft.Container(
        expand=True,
        bgcolor=colors.BG_CONTENT,
        border=ft.Border.all(0.5, colors.BORDER),
        padding=0,
        content=ft.Stack(
            expand=True,
            controls=[
                ft.Container(
                    content=carrusel,
                    alignment=ft.Alignment.CENTER,
                    left=16,
                    right=16,
                    top=19,
                    height=266,
                ),
                ft.Container(
                    content=boton_portada_izquierda,
                    left=24,
                    top=132,
                ),
                ft.Container(
                    content=boton_portada_derecha,
                    right=24,
                    top=132,
                ),
                ft.Container(
                    content=playlist,
                    left=16,
                    right=16,
                    top=300,
                    bottom=88,
                ),
                ft.Container(
                    content=barra,
                    alignment=ft.Alignment.CENTER,
                    left=0,
                    right=0,
                    bottom=16,
                ),
            ],
        ),
    )