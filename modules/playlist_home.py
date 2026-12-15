import asyncio

import flet as ft

from modules.componets import colors


class SongRow(ft.Container):

    def __init__(
        self,
        numero,
        song_name,
        artist_name,
        duration,
        sonando=False,  
        on_click=None,
    ):

        self.numero = numero
        self.song_name = song_name
        self.artist_name = artist_name
        self.duration = duration

        self.texto_numero = ft.Text(
            "▶" if sonando else str(self.numero),
            width=30,
            size=13,
            color=colors.ACCENT if sonando else colors.ICON_IDLE,
            weight=ft.FontWeight.BOLD if sonando else None,
        )

        super().__init__(
            content=ft.Row(
                controls=[
                    self.texto_numero,

                    ft.Text(
                        self.song_name,
                        expand=True,
                        size=13,
                        color=colors.WHITE,
                    ),

                    ft.Text(
                        self.artist_name,
                        width=120,
                        size=12,
                        color=colors.TEXT_LIGHT,
                    ),

                    ft.Text(
                        self.duration,
                        width=45,
                        size=12,
                        color=colors.TEXT_LIGHT,
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=10,
            border_radius=10,
            # CAMBIO GUI: el fondo resalta la canción que suena, igual que el ▶.
            bgcolor=colors.BG_ROW_SELECTED if sonando else None,
            on_click=on_click,
        )


class PlaylistHome(ft.Container):

    def __init__(self, canciones=None, on_song_selected=None):

        self.canciones = canciones or []
        self.on_song_selected = on_song_selected
        self.filas = []
        self.indice_seleccionado = 0

        self._firma = None
        self._indice_actual = None

        # ENCABEZADO
        self.encabezado = ft.Row(
            controls=[
                ft.Text(
                    "Playlist",
                    size=20,
                    weight=ft.FontWeight.BOLD,
                    color=colors.WHITE,
                ),
            ],
        )

        # CAMBIO GUI: línea blanca que separa el título de la lista.
        self.divisor = ft.Divider(
            height=1,
            thickness=1,
            color=colors.DIVIDER,
        )

        # LISTA DE CANCIONES
        self.lista = ft.ListView(
            controls=[],
            expand=True,
            spacing=5,
            padding=5,
        )
        self.mensaje_vacio = ft.Container(
            content=ft.Text(
                "Ya no hay pulgas en la cola",
                size=13,
                color=colors.TEXT_LIGHT,
            ),
            alignment=ft.Alignment.CENTER,
            expand=True,
            visible=False,
        )

        # CREAR FILAS
        self.crear_canciones()

        super().__init__(
            content=ft.Column(
                controls=[
                    self.encabezado,
                    self.divisor,
                    self.lista,
                    self.mensaje_vacio,
                ],
                spacing=10,
                expand=True,
            ),
            expand=True,
            padding=10,
        )

    # ---------------- utilidades internas ----------------

    def _firma_de(self, canciones):
        # AGREGADO: "sonando" entra en la firma. En Flet 1.0.5 las filas que se
        # reenvían con la misma key quedan "frozen" y mutarlas lanza
        # "Frozen controls cannot be updated", así que el ▶ se resuelve
        # reconstruyendo las filas en crear_canciones().
        return tuple(
            (
                c.get("titulo"),
                c.get("artista"),
                c.get("duracion"),
                c.get("sonando", False),
            )
            for c in canciones
        )

    def _indice_sonando(self):
        for i, cancion in enumerate(self.canciones):
            if cancion.get("sonando", False):
                return i
        return None

    def _refrescar_vista(self):
        try:
            self.update()
        except RuntimeError:
            # La vista se cambió y este control ya no está montado.
            pass

    def _programar_scroll(self):
        """CAMBIO GUI: pide el desplazamiento en la misma página de Flet."""
        if self._indice_actual is None:
            return
        try:
            self.page.run_task(self._desplazar_a_actual)
        except RuntimeError:
            # Todavía no está montado en la página.
            pass

    async def _desplazar_a_actual(self):
        """CAMBIO GUI: desplaza la lista para que la fila ▶ quede visible.

        Se usa scroll_to con la key de la fila, que desplaza lo justo para
        mostrarla. Así el resaltado baja de una en una en vez de volver arriba.
        """
        indice = self._indice_actual
        if indice is None or indice >= len(self.filas):
            return

        # Pequeña espera para que Flet termine de pintar la lista.
        await asyncio.sleep(0.15)

        try:
            await self.lista.scroll_to(
                scroll_key=f"fila_{indice}",
                duration=300,
            )
        except Exception:
            # Si la lista ya no existe o no se puede desplazar, no es crítico.
            pass

    # ---------------- construcción de filas ----------------

    def crear_canciones(self):

        # CAMBIO GUI: la lista se reconstruye cuando cambia su contenido.
        self.lista.controls.clear()
        self.filas.clear()

        # CAMBIO GUI: sin canciones se oculta la lista y se muestra el aviso.
        self.lista.visible = bool(self.canciones)
        self.mensaje_vacio.visible = not self.canciones

        # CAMBIO GUI: se guarda el estado para comparar en el próximo refresco.
        self._firma = self._firma_de(self.canciones)
        self._indice_actual = self._indice_sonando()

        if not self.canciones:
            return

        for i, cancion in enumerate(self.canciones):

            fila = SongRow(
                # CAMBIO GUI: numeración estable según su posición en la lista.
                numero=i + 1,
                # CAMBIO GUI: .get evita errores si falta artista o duración.
                song_name=cancion.get("titulo", "Sin título"),
                artist_name=cancion.get("artista") or "—",
                duration=cancion.get("duracion") or "--:--",
                sonando=cancion.get("sonando", False),
                on_click=self.seleccionar_cancion(i),
            )

            # CAMBIO GUI: key para poder hacer scroll_to a esta fila.
            fila.key = f"fila_{i}"

            self.filas.append(fila)
            self.lista.controls.append(fila)

    def actualizar(self, canciones):
        """CAMBIO GUI: refresca la playlist con la cola actual del bot.

        La llama el temporizador de view/home_view.py cada segundo. Como la
        firma incluye qué canción suena, cualquier cambio (contenido o ▶)
        reconstruye las filas y restaura el scroll.
        """
        if canciones == self.canciones:
            return

        nueva_firma = self._firma_de(canciones)

        self.canciones = canciones

        # CAMBIO GUI: mantiene la selección dentro de la nueva lista.
        self.indice_seleccionado = min(
            self.indice_seleccionado, max(len(canciones) - 1, 0)
        )

        if nueva_firma == self._firma:
            return

        self.crear_canciones()
        self._refrescar_vista()
        self._programar_scroll()

    def seleccionar_cancion(self, indice):

        def evento(e):

            self.indice_seleccionado = indice
            if self.on_song_selected:
                self.on_song_selected(self.canciones[indice])

        return evento
