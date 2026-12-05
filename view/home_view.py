import flet as ft

from modules.componets import colors
from modules.player_home import PlayerHome


def home():

    # ALEATORIO
    def alternar_aleatorio(e):
        print("Aleatorio:", e.control._activo)

    # FAVORITO
    def alternar_favorito(e):
        print("Favorito:", e.control._activo)

    # REPRODUCIR / PAUSAR
    def alternar_reproduccion(e):
        print("Reproduciendo:", e.control._activo)

    # CANCION ANTERIOR
    def cancion_anterior(e):
        print("Canción anterior")

    # SIGUIENTE CANCION
    def siguiente_cancion(e):
        print("Siguiente canción")

    barra = PlayerHome(
        on_aleatorio=alternar_aleatorio,
        on_anterior=cancion_anterior,
        on_play=alternar_reproduccion,
        on_siguiente=siguiente_cancion,
        on_favorito=alternar_favorito,
    )

    return ft.Container(
        expand=True,
        bgcolor=colors.BG_CONTENT,
        border=ft.Border.all(0.5, colors.BORDER),
        padding=0,
        content=ft.Container(
            content=barra,
            alignment=ft.Alignment.BOTTOM_CENTER,
            padding=ft.Padding.only(left=16, right=16, bottom=16),
            expand=True,
        ),
    )
