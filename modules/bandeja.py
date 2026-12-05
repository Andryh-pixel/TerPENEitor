import ctypes
import sys
import threading

import flet as ft

from config.logger import registrar

try:
    import pystray
    from PIL import Image
except Exception:  # sin bandeja la app sigue funcionando
    pystray = None

_TITULO = "TerPENEitor"


if pystray is not None:

    class _IconoBandeja(pystray.Icon):#icono de la bandeja que despliega
                                      #el menu tambien con el clic izquierdo

        def __call__(self):
            # pystray usa el clic izquierdo para ejecutar el elemento por
            # defecto; aqui lo redirigimos al menu completo (Abrir / Salir).
            try:
                self._mostrar_menu()
            except Exception:
                super().__call__()

        def _mostrar_menu(self):
            # Mismo procedimiento que pystray usa para el clic derecho,
            # reutilizando su menu ya construido.
            from pystray._util import win32

            equipo = getattr(self, "_menu_handle", None)
            hwnd = getattr(self, "_hwnd", None)
            menu_hwnd = getattr(self, "_menu_hwnd", None)
            if not equipo or not hwnd or not menu_hwnd:
                return

            hmenu, descriptores = equipo
            win32.SetForegroundWindow(hwnd)

            punto = ctypes.wintypes.POINT()
            win32.GetCursorPos(ctypes.byref(punto))

            indice = win32.TrackPopupMenuEx(
                hmenu,
                win32.TPM_RIGHTALIGN | win32.TPM_BOTTOMALIGN
                | win32.TPM_RETURNCMD,
                punto.x,
                punto.y,
                menu_hwnd,
                None)
            if indice > 0:
                descriptores[indice - 1](self)


class Bandeja:#icono permanente en la bandeja del sistema,
              #permanece visible aunque la ventana este abierta

    def __init__(
        self,
        page: ft.Page,
        ruta_icono,
        al_abrir=None,
        al_salir=None,
        titulo=_TITULO,
    ):

        self._page = page
        self._ruta_icono = str(ruta_icono)
        self._al_abrir = al_abrir
        self._al_salir = al_salir
        self._titulo = titulo

        self._icono = None
        self._hilo = None
        self._lock = threading.Lock()

    def iniciar(self):
        if pystray is None:
            registrar("[bandeja] pystray/Pillow no disponibles")
            return

        with self._lock:
            if self._hilo is not None and self._hilo.is_alive():
                return
            self._hilo = threading.Thread(target=self._ejecutar, daemon=True)
            self._hilo.start()

    def detener(self):
        icono = self._icono
        self._icono = None
        if icono is None:
            return
        try:
            icono.stop()
        except Exception as error:
            registrar(f"[bandeja] no se pudo detener el icono: {error}")

    def _ejecutar(self):
        try:
            imagen = Image.open(self._ruta_icono)
        except Exception as error:
            registrar(f"[bandeja] no se pudo abrir el icono: {error}")
            return

        menu = pystray.Menu(
            pystray.MenuItem("Abrir", self._al_clic_abrir, default=True),
            pystray.MenuItem("Salir", self._al_clic_salir),
        )

        try:
            clase = _IconoBandeja if sys.platform == "win32" else pystray.Icon
            self._icono = clase(self._titulo, imagen, self._titulo, menu)
        except Exception as error:
            registrar(f"[bandeja] no se pudo crear el icono: {error}")
            return

        try:
            self._icono.run()
        except Exception as error:
            registrar(f"[bandeja] el icono se detuvo: {error}")

    def _al_clic_abrir(self, _icono=None, _item=None):
        if self._al_abrir:
            self._al_abrir()

    def _al_clic_salir(self, _icono=None, _item=None):
        if self._al_salir:
            self._al_salir()
