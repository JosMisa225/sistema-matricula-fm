"""Validaciones y utilidades compartidas (backend)."""
import re
from datetime import date, datetime
from decimal import Decimal

from modulos.base import ErrorValidacion

RE_NOMBRE = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ'’ \-]*$")
RE_DNI = re.compile(r"^(\d{4})-?(\d{4})-?(\d{5})$")
RE_TEL = re.compile(r"^(?:\+?504[ \-]?)?([2-9]\d{3})[ \-]?(\d{4})$")
RE_USUARIO = re.compile(r"^[A-Za-z0-9._\-]{3,50}$")
RE_MONTO = re.compile(r"^\d{1,8}(\.\d{1,2})?$")

EDAD_ESTUDIANTE = (3, 25)
EDAD_ADULTO = 18


def like(q):
    """Escapa comodines de LIKE y arma el patrón %q%."""
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def edad(nacimiento, hoy=None):
    hoy = hoy or date.today()
    return hoy.year - nacimiento.year - ((hoy.month, hoy.day) < (nacimiento.month, nacimiento.day))


class Validador:
    """Acumula errores; `lanzar()` los convierte en ErrorValidacion."""
    def __init__(self):
        self.errores = []

    def error(self, msg):
        self.errores.append(msg)

    def lanzar(self):
        if self.errores:
            raise ErrorValidacion(self.errores)

    def texto(self, valor, etiqueta, obligatorio=True, maximo=50, minimo=1):
        v = re.sub(r"\s+", " ", (valor or "").strip())
        if not v:
            if obligatorio:
                self.error(f"{etiqueta} es obligatorio.")
            return None
        if len(v) < minimo:
            self.error(f"{etiqueta} debe tener al menos {minimo} caracteres.")
        if len(v) > maximo:
            self.error(f"{etiqueta} no puede superar {maximo} caracteres.")
        return v

    def nombre(self, valor, etiqueta, obligatorio=True):
        v = self.texto(valor, etiqueta, obligatorio, 50, 2)
        if v and not RE_NOMBRE.match(v):
            self.error(f"{etiqueta} solo puede contener letras, espacios, guion y apóstrofo.")
        return v

    def opcion(self, valor, etiqueta, permitidas):
        if valor not in permitidas:
            self.error(f"Seleccione un valor válido para {etiqueta}.")
            return None
        return valor

    def dni(self, valor):
        v = (valor or "").strip()
        if not v:
            self.error("El DNI es obligatorio.")
            return None
        m = RE_DNI.match(v)
        if not m:
            self.error("DNI inválido: debe tener 13 dígitos (ej. 0601200500123; los guiones son opcionales).")
            return None
        if not (1 <= int(m.group(1)[:2]) <= 18 and 1 <= int(m.group(1)[2:]) <= 99):
            self.error("DNI inválido: los primeros 4 dígitos deben ser un código de municipio válido (ej. 0601 = Choluteca).")
            return None
        return m.group(1) + m.group(2) + m.group(3)        # se guarda solo con dígitos (13)

    def telefono(self, valor, obligatorio=True):
        v = (valor or "").strip()
        if not v:
            if obligatorio:
                self.error("El número de teléfono es obligatorio.")
            return None
        m = RE_TEL.match(v)
        if not m:
            self.error("Teléfono inválido: debe tener 8 dígitos (ej. 9876-5432), con prefijo +504 opcional.")
            return None
        return m.group(1) + m.group(2)                      # se guarda solo con dígitos (8)

    def usuario(self, valor):
        v = (valor or "").strip()
        if not RE_USUARIO.match(v):
            self.error("El nombre de usuario debe tener de 3 a 50 caracteres (letras, números, punto, guion o guion bajo).")
            return None
        return v

    def clave(self, valor, confirmacion=None, obligatoria=True):
        if not valor and not obligatoria:
            return None
        if len(valor.encode("utf-8")) > 72:
            self.error("La contraseña no puede superar 72 caracteres.")
        elif len(valor) < 8 or not re.search(r"[A-Za-z]", valor) or not re.search(r"\d", valor):
            self.error("La contraseña debe tener al menos 8 caracteres e incluir letras y números.")
        if confirmacion is not None and valor != confirmacion:
            self.error("La confirmación de la contraseña no coincide.")
        return valor

    def id(self, valor, etiqueta):
        v = (valor or "").strip()
        if not v.isdigit() or len(v) > 9 or int(v) == 0:
            self.error(f"Seleccione {etiqueta}.")
            return None
        return int(v)

    def fecha(self, valor, etiqueta, obligatoria=True, permitir_futura=False):
        v = (valor or "").strip()
        if not v:
            if obligatoria:
                self.error(f"{etiqueta} es obligatoria.")
            return None
        try:
            d = datetime.strptime(v, "%Y-%m-%d").date()
        except ValueError:
            self.error(f"{etiqueta} no es una fecha válida (use AAAA-MM-DD).")
            return None
        if d.year < 1900 or d.year > 2100:
            self.error(f"{etiqueta} está fuera de un rango razonable.")
            return None
        if not permitir_futura and d > date.today():
            self.error(f"{etiqueta} no puede ser una fecha futura.")
            return None
        return d

    def edad_rol(self, nacimiento, rol):
        """rol: 'estudiante' (3-25 años) o 'adulto' (tutor/usuario, 18+)."""
        if not nacimiento:
            return
        e = edad(nacimiento)
        if rol == "estudiante" and not (EDAD_ESTUDIANTE[0] <= e <= EDAD_ESTUDIANTE[1]):
            self.error(f"La fecha de nacimiento no es coherente con un estudiante (edad {e}; se esperan {EDAD_ESTUDIANTE[0]} a {EDAD_ESTUDIANTE[1]} años).")
        if rol == "adulto" and e < EDAD_ADULTO:
            self.error(f"Un tutor o usuario del sistema debe ser mayor de {EDAD_ADULTO} años (edad {e}).")
        if e > 110:
            self.error("La fecha de nacimiento no es coherente (más de 110 años).")

    def monto(self, valor, etiqueta, permitir_cero=False):
        v = (valor or "").strip()
        if not RE_MONTO.match(v):
            self.error(f"{etiqueta} debe ser un número decimal válido, sin letras ni signos (ej. 950.00).")
            return None
        d = Decimal(v)
        if (permitir_cero and d < 0) or (not permitir_cero and d <= 0):
            self.error(f"{etiqueta} debe ser {'cero o mayor' if permitir_cero else 'mayor que cero'}.")
            return None
        return d.quantize(Decimal("0.01"))


def rango_fechas(v, inicio, fin, etiqueta_inicio, etiqueta_fin):
    if inicio and fin and fin < inicio:
        v.error(f"{etiqueta_fin} no puede ser anterior a {etiqueta_inicio}.")
