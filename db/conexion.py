"""Pool sencillo de conexiones PyMySQL y helpers de consulta/transacción."""
import contextlib
import queue

import pymysql
import pymysql.cursors

from config import DB_CONFIG, POOL_SIZE

_pool = queue.Queue(maxsize=POOL_SIZE)


def _nueva():
    return pymysql.connect(
        **DB_CONFIG,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,          # las transacciones usan begin()/commit() explícitos
        connect_timeout=8,
    )


def _tomar():
    try:
        c = _pool.get_nowait()
    except queue.Empty:
        return _nueva()
    try:
        c.ping(reconnect=True)
        return c
    except Exception:
        return _nueva()


def _devolver(c):
    try:
        if c.open:
            c.rollback()
            _pool.put_nowait(c)
            return
    except Exception:
        pass
    try:
        c.close()
    except Exception:
        pass


@contextlib.contextmanager
def conexion():
    c = _tomar()
    try:
        yield c
    finally:
        _devolver(c)


def consultar(sql, params=()):
    """SELECT -> lista de diccionarios."""
    with conexion() as c, c.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def una_fila(sql, params=()):
    with conexion() as c, c.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def escalar(sql, params=()):
    fila = una_fila(sql, params)
    return next(iter(fila.values())) if fila else None


def ejecutar(sql, params=()):
    """INSERT/UPDATE/DELETE aislado (autocommit). Devuelve (filas, ultimo_id)."""
    with conexion() as c, c.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount, cur.lastrowid


@contextlib.contextmanager
def transaccion():
    """Transacción atómica: begin() al entrar, commit() al salir bien,
    rollback() ante CUALQUIER excepción (que se vuelve a lanzar).

        with transaccion() as cur:
            cur.execute(...)
    """
    with conexion() as c:
        c.begin()
        cur = c.cursor()
        try:
            yield cur
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            cur.close()


def probar_conexion():
    return escalar("SELECT 1") == 1
