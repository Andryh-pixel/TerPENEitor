from urllib.parse import parse_qs, urlparse

import flet as ft

# Medidas base del diseño original 
BASE_ANCHO = 850
BASE_ALTO = 370


POSICIONES = [
    (-2, 45, 88, 175, 195, 0.50),
    (-1, 165, 71, 205, 228, 0.75),
    (0, 300, 46, 250, 278, 1.0),
    (1, 495, 71, 205, 228, 0.75),
    (2, 650, 88, 175, 195, 0.50),
]


def _id_youtube(url):
    #Devuelve el id de un vídeo de YouTube a partir de su URL
    try:
        partes = urlparse(url or "")
    except ValueError:
        return None

    host = (partes.netloc or "").lower()
    trozos = [t for t in (partes.path or "").split("/") if t]

    if host.endswith("youtu.be"):
        return trozos[0] if trozos else None

    if "youtube.com" in host:
        if trozos and trozos[0] in ("shorts", "embed", "live", "v"):
            return trozos[1] if len(trozos) > 1 else None
        return parse_qs(partes.query).get("v", [None])[0] or None

    return None


def caratula_de(cancion):
    """Obtiene la carátula de una canción de la cola/historial del bot.

    - Usa la clave 'thumbnail' o 'caratula' si la canción ya la trae.
    - Si no, la deduce del id del vídeo cuando la URL es de YouTube.
    - Devuelve None cuando no hay portada (FTP, archivos locales...); en ese
      caso la tarjeta del carrusel pinta un marcador con un icono de música.
    """
    if not cancion:
        return None

    directa = cancion.get("thumbnail") or cancion.get("caratula")
    if directa:
        return directa

    video_id = _id_youtube(cancion.get("url"))
    if video_id:
        return f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"

    return None


class CoverCarousel(ft.Container):
    def __init__(
        self,
        caratulas=None,
        indice_actual=0,
        circular=False,
        escala=1.0,
        texto_vacio="Aún no hay canciones",
    ):

        self.caratulas = list(caratulas or [])
        self.indice_actual = indice_actual
        self.circular = circular
        self.escala = escala
        self.texto_vacio = texto_vacio

        self.ancho = self._px(BASE_ANCHO)
        self.alto = self._px(BASE_ALTO)

        self.pila = ft.Stack(
            controls=self._crear_caratulas(),
            width=self.ancho,
            height=self.alto,
            alignment=ft.Alignment.CENTER,
        )

        super().__init__(
            content=self.pila,
            width=self.ancho,
            height=self.alto,
            alignment=ft.Alignment.CENTER,
        )

    # ---------------- estado ----------------

    @property
    def total(self):
        return len(self.caratulas)

    def puede_anterior(self):
        if self.total <= 1:
            return False
        return self.circular or self.indice_actual > 0

    def puede_siguiente(self):
        if self.total <= 1:
            return False
        return self.circular or self.indice_actual < self.total - 1

    def mover(self, delta):
        """Mueve el centro del carrusel sin tocar la reproducción."""
        if self.total <= 1:
            return

        nuevo = self.indice_actual + delta

        if self.circular:
            nuevo %= self.total
        elif nuevo < 0 or nuevo >= self.total:
            return

        if nuevo == self.indice_actual:
            return

        self._pintar(indice_actual=nuevo)

    # ---------------- construcción ----------------

    def _px(self, valor):
        return int(round(valor * self.escala))

    def _crear_contenido(self, imagen, ancho, alto, padding):
        if imagen:
            return ft.Image(
                src=imagen,
                width=ancho - padding * 2,
                height=alto - padding * 2,
                fit=ft.BoxFit.COVER,
                border_radius=self._px(14),
            )

        # Sin portada (FTP, archivos locales...): marcador con icono.
        return ft.Container(
            width=ancho - padding * 2,
            height=alto - padding * 2,
            border_radius=self._px(14),
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_LEFT,
                end=ft.Alignment.BOTTOM_RIGHT,
                colors=["#3A2B55", "#1F1830"],
            ),
            alignment=ft.Alignment.CENTER,
            content=ft.Icon(
                ft.Icons.MUSIC_NOTE,
                size=self._px(52),
                color="#88FFFFFF",
            ),
        )

    def _crear_tarjeta(self, imagen, ancho, alto, opacidad):

        ancho = self._px(ancho)
        alto = self._px(alto)
        padding = max(2, self._px(6))

        return ft.Container(
            content=self._crear_contenido(imagen, ancho, alto, padding),
            width=ancho,
            height=alto,
            padding=padding,
            bgcolor="#22FFFFFF",
            border=ft.Border.all(1, "#99FFFFFF"),
            border_radius=self._px(20),
            shadow=ft.BoxShadow(
                blur_radius=self._px(20),
                spread_radius=1,
                color="#55000000",
                offset=ft.Offset(0, self._px(8)),
            ),
            opacity=opacidad,
        )

    def _crear_caratulas(self):

        total = self.total

        if not total:
            return [
                ft.Text(
                    self.texto_vacio,
                    size=max(11, self._px(14)),
                    color="#88FFFFFF",
                )
            ]

        controles = []

        for desplazamiento, izquierda, arriba, ancho, alto, opacidad in POSICIONES:

            indice = self.indice_actual + desplazamiento

            if self.circular and total >= len(POSICIONES):
                indice %= total
            elif indice < 0 or indice >= total:
                continue

            tarjeta = self._crear_tarjeta(
                self.caratulas[indice],
                ancho,
                alto,
                opacidad,
            )

            tarjeta.left = self._px(izquierda)
            tarjeta.top = self._px(arriba)

            controles.append((abs(desplazamiento), tarjeta))

        # En Stack el último control se pinta encima: las tarjetas más
        # alejadas del centro van primero y la central queda siempre arriba.
        controles.sort(key=lambda item: item[0], reverse=True)

        return [tarjeta for _, tarjeta in controles]

    # ---------------- refresco ----------------

    def _pintar(self, caratulas=None, indice_actual=None):

        if caratulas is not None:
            self.caratulas = list(caratulas)

        if indice_actual is not None:
            self.indice_actual = indice_actual

        if self.caratulas:
            self.indice_actual = max(
                0, min(self.indice_actual, len(self.caratulas) - 1)
            )
        else:
            self.indice_actual = 0

        self.pila.controls = self._crear_caratulas()

        try:
            self.update()
        except RuntimeError:
            # La vista se cambió y este control ya no está montado.
            pass

    def actualizar(self, caratulas=None, indice_actual=None):

        self._pintar(caratulas=caratulas, indice_actual=indice_actual)


def main(page: ft.Page):

    page.title = "Prueba · CoverCarousel"
    page.bgcolor = "#101018"
    page.padding = 0
    page.window.width = 1000
    page.window.height = 640

    caratulas = [
        f"https://picsum.photos/seed/cover{i}/400/600"
        for i in range(1, 9)
    ]

    carrusel = CoverCarousel(
        caratulas=caratulas,
        indice_actual=0,
        circular=True,
    )

    indicador = ft.Text(
        value=f"1 / {len(caratulas)}",
        size=14,
        color="#CCFFFFFF",
        weight=ft.FontWeight.W_600,
    )

    def mover(delta):

        carrusel.mover(delta)

        indicador.value = f"{carrusel.indice_actual + 1} / {carrusel.total}"
        indicador.update()

    boton_izquierda = ft.IconButton(
        icon=ft.Icons.CHEVRON_LEFT,
        icon_size=34,
        icon_color="#FFFFFF",
        bgcolor="#22FFFFFF",
        tooltip="Anterior",
        on_click=lambda e: mover(-1),
    )

    boton_derecha = ft.IconButton(
        icon=ft.Icons.CHEVRON_RIGHT,
        icon_size=34,
        icon_color="#FFFFFF",
        bgcolor="#22FFFFFF",
        tooltip="Siguiente",
        on_click=lambda e: mover(1),
    )

    navegacion = ft.Row(
        controls=[boton_izquierda, indicador, boton_derecha],
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=20,
    )

    fondo = ft.Container(
        expand=True,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=["#14141E", "#1E1B2E", "#0D0D12"],
        ),
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            controls=[
                ft.Text(
                    "Cover Carousel",
                    size=24,
                    weight=ft.FontWeight.BOLD,
                    color="#FFFFFF",
                ),
                ft.Text(
                    "Las 5 carátulas siempre visibles",
                    size=13,
                    color="#88FFFFFF",
                ),
                carrusel,
                navegacion,
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=22,
        ),
    )

    page.add(fondo)


if __name__ == "__main__":
    ft.run(main)