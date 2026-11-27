"""Punto de entrada del servicio Usuarios (puerto 5001). Ejecutar desde esta carpeta."""

from eventpass_common.serving import serve
from src.bootstrap import create_app

app = create_app()

if __name__ == "__main__":
    serve(app)
