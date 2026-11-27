"""Punto de entrada del servicio Usuarios (puerto 5001). Ejecutar desde esta carpeta.

Falla al importarse si falta JWT_PRIVATE_KEY o la configuración JWT (arranque cerrado).
"""

from eventpass_common.serving import serve
from src.bootstrap import create_production_app

app = create_production_app()

if __name__ == "__main__":
    serve(app)
