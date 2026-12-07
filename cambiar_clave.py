"""Cambia la contraseña de un usuario (guarda hash bcrypt).
Uso:  python cambiar_clave.py admin.morazan NuevaClave123*
"""
import sys, bcrypt, pymysql
from config import DB_CONFIG

if len(sys.argv) != 3:
    sys.exit(__doc__)
usuario, clave = sys.argv[1], sys.argv[2]
if len(clave) < 8:
    sys.exit("La contraseña debe tener al menos 8 caracteres.")
h = bcrypt.hashpw(clave.encode(), bcrypt.gensalt(12)).decode()
cn = pymysql.connect(**DB_CONFIG, autocommit=True)
with cn.cursor() as c:
    n = c.execute("UPDATE Usuario SET Password=%s WHERE Nombre_usuario=%s", (h, usuario))
print("Contraseña actualizada." if n else "Usuario no encontrado.")
