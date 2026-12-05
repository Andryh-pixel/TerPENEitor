import flet as ft

from modules.componets import BotonIcono, colors

# Rutas de los SVG. Son marcadores temporales reutilizando assets/icons;
# cambia aquí los archivos o las rutas por los iconos definitivos.
ICONOS = {
    "aleatorio": "icons/random.svg",
    "aleatorio_activo": "icons/exit.svg",#hacer animacion para esta parte
    "anterior": "icons/skip-back.svg",
    "play": "icons/play.svg",
    "pausa": "icons/pause.svg",
    "siguiente": "icons/skip-forward.svg",
    "favorito": "icons/favorite.svg",
    "favorito_activo": "icons/house.svg",#tambien para este
}


class PlayerHome(ft.Container):#barra de reproduccion completa:
                                #reune los botones y los expone como atributos
    def __init__(
        self,
        on_aleatorio=None,
        on_anterior=None,
        on_play=None,
        on_siguiente=None,
        on_favorito=None,
        ancho=500,
        alto=53,
    ):

        # BOTON ALEATORIO
        self.boton_aleatorio = BotonIcono(
            ICONOS["aleatorio"],
            "Reproducción aleatoria",
            on_aleatorio,
            icono_activo=ICONOS["aleatorio_activo"],
            color=colors.ICON_IDLE,
            color_activo=colors.ACCENT_SHUFFLE,
        )

        # CANCION ANTERIOR
        self.boton_anterior = BotonIcono(
            ICONOS["anterior"],
            "Anterior",
            on_anterior,
            color=colors.ICON_ACTIVE,
        )

        # PLAY / PAUSE
        # El círculo morado es el fondo de este BotonIcono (fondo=colors.ACCENT).
        #   - Diámetro del círculo: boton_px=44
        #   - Tamaño del icono:     icono_px=22
        # El centrado del icono se hace en BotonIcono (modules/componets.py).
        # Si quieres moverlo a mano, ajusta allí el alignment o añade un
        # margin al _imagen de este botón.
        self.boton_play = BotonIcono(
            ICONOS["play"],
            "Reproducir / Pausar",
            on_play,
            icono_activo=ICONOS["pausa"],
            color=colors.WHITE,
            fondo=colors.ACCENT,
            icono_px=22,
            boton_px=44,
        )

        # SIGUIENTE CANCION
        self.boton_siguiente = BotonIcono(
            ICONOS["siguiente"],
            "Siguiente",
            on_siguiente,
            color=colors.ICON_ACTIVE,
        )

        # BOTON FAVORITO
        self.boton_favorito = BotonIcono(
            ICONOS["favorito"],
            "Favorito",
            on_favorito,
            icono_activo=ICONOS["favorito_activo"],
            color=colors.ICON_IDLE,
            color_activo=colors.ACCENT_FAVORITE,
        )

        super().__init__(
            content=ft.Row(
                controls=[
                    self.boton_aleatorio,
                    self.boton_anterior,
                    self.boton_play,
                    self.boton_siguiente,
                    self.boton_favorito,
                ],
                spacing=6,
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),

            # TAMAÑO DE LA BARRA COMPLETA (ancho y alto)
            width=ancho,
            height=alto,
            # El botón de play mide 44 px. Para que el círculo entre y quede
            # centrado: alto(53) - 2 * padding_vertical(4) = 45 px.
            # Si cambias "alto" o "boton_px", ajusta este padding.
            padding=ft.Padding.symmetric(horizontal=14, vertical=4),
            bgcolor=colors.BG_PLAYER,
            border=ft.Border.all(1, colors.BORDER_PLAYER),
            border_radius=32,
            blur=12,
            shadow=ft.BoxShadow(
                blur_radius=20,
                color="#66000000",
                offset=ft.Offset(0, 4),
            ),
        )