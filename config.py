"""Configuración centralizada del sistema.

Edite los valores por defecto o defina variables de entorno
(FM_DB_HOST, FM_DB_PORT, FM_DB_USER, FM_DB_PASSWORD, FM_DB_NAME, FM_HOST, FM_PORT).
"""
import os

# --- Conexión a MySQL 8 ---------------------------------------------------
DB_CONFIG = {
    "host": os.getenv("FM_DB_HOST", "localhost"),
    "port": int(os.getenv("FM_DB_PORT", "3306")),
    "user": os.getenv("FM_DB_USER", "root"),
    "password": os.getenv("FM_DB_PASSWORD", "TU_CLAVE_DE_MYSQL"),   # <-- CAMBIAR
    "database": os.getenv("FM_DB_NAME", "sistema_matricula_fm_v2"),
}
POOL_SIZE = 5            # conexiones reutilizables

# --- Servidor web ---------------------------------------------------------
SERVER_HOST = os.getenv("FM_HOST", "127.0.0.1")
SERVER_PORT = int(os.getenv("FM_PORT", "8000"))

# --- Sesiones ---------------------------------------------------------------
SESSION_MINUTES = 120    # inactividad máxima antes de pedir login otra vez
MAX_INTENTOS_LOGIN = 5   # intentos fallidos permitidos ...
BLOQUEO_MINUTOS = 5      # ... antes de bloquear temporalmente

NOMBRE_COLEGIO = 'Centro Educativo Privado "Francisco Morazán"'
