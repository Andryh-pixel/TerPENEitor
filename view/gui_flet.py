import os
import sys
import threading
from pathlib import Path

import flet as ft

import config.bot_config as config
import modules.player as player
from config.logger import set_gui_callback
from modules.acrilico_win32 import (
    activar_acrilico,
    reactivar_acrilico,
)
from modules.bandeja import Bandeja
from modules.componets import Encabezado, Taskbar, colors
from view.config_view import config as config_view
from view.ftp_view import ftp
from view.home_view import detener_refresco, home

#verifica si el archivo es exe o no, si es exe toma la ruta del exe, si no, toma la ruta del archivo actual
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent


async def app(page: ft.Page):
    page.bgcolor = colors.TRANSPARENT
    page.window.bgcolor = colors.TRANSPARENT
    page.padding = 0
    page.spacing = 0

    page.title = "TerPENEitor"#turulo para toda la app
    page.window.icon = str(BASE_DIR / "smile.ico")#icono para toda la app
    page.window.width = 1050
    page.window.height = 650
    page.window.min_width = 800
    page.window.min_height = 550
    page.window.frameless = True
    page.window.title_bar_hidden = True
    page.window.title_bar_buttons_hidden = True
    page.window.resizable = True
    # La X (y Alt+F4) nunca cierran la app: solo la esconden en la bandeja.
    page.window.prevent_close = True

    async def ocultar_ventana():
        page.window.visible = False
        page.update()

    async def mostrar_ventana():
        page.window.visible = True
        page.window.minimized = False
        page.update()
        try:
            await page.window.to_front()
        finally:
            # El vigilante de acrilico_win32 también detecta la reapertura,
            # pero se fuerza aquí para no depender de un único disparador.
            reactivar_acrilico()

    async def salir_aplicacion():
        try:
            bandeja.detener()
        except Exception:
            pass
        try:
            config.detener_bot()
        except Exception:
            pass
        # Respaldo por si Flet no termina el proceso al destruir la ventana.
        respaldo = threading.Timer(2.0, lambda: os._exit(0))
        respaldo.daemon = True
        respaldo.start()
        await page.window.destroy()

    async def al_evento_ventana(e):
        if e.type == ft.WindowEventType.CLOSE:
            await ocultar_ventana()
        elif e.type in (
            ft.WindowEventType.SHOW,
            ft.WindowEventType.RESTORE,
            ft.WindowEventType.MAXIMIZE,
            ft.WindowEventType.UNMAXIMIZE,
        ):
            reactivar_acrilico()

    page.window.on_event = al_evento_ventana

    async def btn_min(e):
        page.window.minimized = True
        page.update()

    async def btn_max(e):
        page.window.maximized = not page.window.maximized
        page.update()

    async def btn_close(e):
        await ocultar_ventana()

    taskbar = Taskbar()

    async def mostrar_log(texto):
        actual = taskbar.textbox.value or ""
        taskbar.textbox.value = f"{actual.rstrip()}\n> {texto}".lstrip()
        taskbar.textbox.update()

    def escribir_log(texto):
        if texto.startswith("[acrilico]"):
            return
        page.run_task(mostrar_log, texto)

    set_gui_callback(escribir_log)

    def boton_on(e):
        escribir_log("Estimulando a TerPENEitor...")
        config.iniciar_bot()

    def boton_off(e):
        escribir_log("TerPENEitor fulmino...")
        # CAMBIO GUI: al apagar el bot se vacía la playlist del GUI.
        player.limpiar_todo()
        config.detener_bot()

    def cambiar_vista(vista):
        contenido.content = vista
        contenido.update()

    async def boton_salir(e):
        await salir_aplicacion()

    bandeja = Bandeja(
        page,
        BASE_DIR / "smile.ico",
        al_abrir=lambda: page.run_task(mostrar_ventana),
        al_salir=lambda: page.run_task(salir_aplicacion),
    )
    bandeja.iniciar()

    async def boton_ftp(e):
        # CAMBIO GUI: al salir de Home se detiene su refresco automático.
        detener_refresco()
        cambiar_vista(ftp())

    async def boton_home(e):
        # CAMBIO GUI: home() recibe page y ya invalida por sí mismo
        # el bucle de refresco del Home anterior.
        cambiar_vista(home(page))

    async def boton_config(e):
        # CAMBIO GUI: al salir de Home se detiene su refresco automático.
        detener_refresco()
        cambiar_vista(config_view())

    taskbar.boton_on.on_click = boton_on
    taskbar.boton_off.on_click = boton_off
    taskbar.boton_salir.on_click = boton_salir
    taskbar.boton_ftp.on_click = boton_ftp
    taskbar.boton_home.on_click = boton_home
    taskbar.boton_config.on_click = boton_config

    encabezado = Encabezado(on_min=btn_min,
                            on_max=btn_max,
                            on_close=btn_close,)
    
    contenido = ft.Container(
    expand=True,)
    contenido.content = home(page)

    ventana = ft.Container(
        content=ft.Column(
            controls=[
                encabezado,
                ft.Row(
                    controls=[
                        taskbar,
                        contenido,
                    ],
                    spacing=0,
                    expand=True,
                    vertical_alignment=ft.CrossAxisAlignment.STRETCH,     
                ),
            ],
            spacing=0,
            expand=True,
            
        ),
        padding=0,
        expand=True,
    )

    page.add(ventana)
    page.update()
    activar_acrilico()