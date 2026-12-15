"""Alertas de stock bajo (RN-23): evaluación dentro de la transacción y webhook a n8n después.

Dos mitades que no se mezclan:

1. `evaluar` corre DENTRO de la transacción de la operación, con la variante ya bloqueada y su
   stock final. Abre o cierra la alerta en `alertas_stock` y anota en `sesion.info` los ids de las
   alertas nuevas. Un rollback descarta esa anotación: no sale nada.
2. Tras el `COMMIT` (evento `after_commit` de la sesión) los ids pasan a un hilo aparte que envía el
   webhook y guarda `enviada` o `fallida`. Ese hilo abre su propia sesión, así que la solicitud
   responde sin esperar a n8n y no retiene su conexión a la base. Si el proceso muere con una alerta
   `pendiente`, esa alerta sigue abierta y visible en `GET /api/alertas-stock`.
"""

import json
import logging
import re
from collections.abc import Iterable
from concurrent.futures import CancelledError, Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
from threading import Lock
from urllib import request
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from sqlalchemy import event, func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models import AlertaStock, Producto, Variante
from app.schemas.comun import ZONA_PANAMA

logger = logging.getLogger(__name__)

INDICE_ABIERTA = "uq_alertas_stock_variante_abierta"
ERROR_MAXIMO = 200
_PENDIENTES = "alertas_pendientes"  # clave de `Session.info`: ids de alertas nuevas sin enviar
_MOTOR = "alertas_motor"  # clave de `Session.info`: motor de esa sesión


# ---------- Evaluación (dentro de la transacción) ----------


def evaluar(sesion: Session, variantes: Iterable[Variante]) -> None:
    """Abre o cierra la alerta de cada variante según su stock final (RN-23).

    Debe llamarse con las variantes ya bloqueadas (`FOR UPDATE`) y con el stock definitivo, en la
    transacción de la operación. No confirma nada. El índice único parcial de `alertas_stock` es la
    garantía final: si otra transacción ganó la carrera, aquí solo se descarta el duplicado.
    """
    variantes = sorted(variantes, key=lambda v: v.id)
    if not variantes:
        return
    abiertas = {  # una sola consulta para todas las variantes
        alerta.variante_id: alerta
        for alerta in sesion.scalars(
            select(AlertaStock).where(
                AlertaStock.variante_id.in_([v.id for v in variantes]),
                AlertaStock.repuesta_en.is_(None),
            )
        )
    }
    for variante in variantes:
        abierta = abiertas.get(variante.id)
        if variante.stock > variante.stock_minimo:
            if abierta is not None:
                abierta.repuesta_en = func.now()  # repuesta: ya puede emitirse otra
        elif abierta is None:
            _abrir(sesion, variante)


def _abrir(sesion: Session, variante: Variante) -> None:
    alerta = AlertaStock(
        variante_id=variante.id,
        stock_al_emitir=variante.stock,
        stock_minimo=variante.stock_minimo,
    )
    try:
        with sesion.begin_nested():  # un punto de guardado: una carrera no tumba la operación
            sesion.add(alerta)
            sesion.flush()
    except IntegrityError as error:
        if getattr(error.orig.diag, "constraint_name", None) != INDICE_ABIERTA:
            raise
        return  # ya hay una alerta abierta: no se repite
    sesion.info.setdefault(_PENDIENTES, []).append(alerta.id)
    sesion.info[_MOTOR] = sesion.get_bind().engine


def _despues_del_commit(sesion: Session) -> None:
    # SQLAlchemy también dispara `after_commit` al liberar cada punto de guardado
    # (`begin_nested`): solo el commit de la transacción raíz publica algo.
    if sesion.in_nested_transaction():
        return
    ids = sesion.info.pop(_PENDIENTES, None)
    motor = sesion.info.pop(_MOTOR, None)
    if ids and motor is not None:
        try:
            _encolar(motor, ids)
        except Exception:  # la operación ya está confirmada: nunca debe fallar por el aviso
            logger.exception("No se pudo encolar el envío de las alertas %s", ids)
            # Las alertas quedan `pendiente` (visibles); al arrancar la API se marcan `fallida`.


def _despues_del_rollback(sesion: Session) -> None:
    # Revertir un punto de guardado no descarta lo ya anotado por la transacción raíz.
    if sesion.in_nested_transaction():
        return
    sesion.info.pop(_PENDIENTES, None)  # un rollback nunca envía nada
    sesion.info.pop(_MOTOR, None)


event.listen(Session, "after_commit", _despues_del_commit)
event.listen(Session, "after_rollback", _despues_del_rollback)


# ---------- Envío (después del commit, en un hilo aparte) ----------

_ejecutor: ThreadPoolExecutor | None = None
_futuros: list[Future] = []
_candado = Lock()


def _encolar(motor: Engine, ids: list[int]) -> None:
    global _ejecutor
    with _candado:
        if _ejecutor is None:
            _ejecutor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="alertas-n8n")
        _futuros[:] = [f for f in _futuros if not f.done()]
        _futuros.append(_ejecutor.submit(_enviar_alertas, motor, ids))


def esperar_envios(timeout: float = 10.0) -> None:
    """Espera a que terminen los envíos en curso. Para pruebas y para cerrar el proceso."""
    with _candado:
        pendientes = list(_futuros)
    for futuro in pendientes:
        try:
            futuro.result(timeout=timeout)
        except CancelledError:
            pass


def cerrar() -> None:
    """Al apagar la API: no espera la cola; cancela lo que no empezó (queda `pendiente`)."""
    global _ejecutor
    with _candado:
        ejecutor, _ejecutor = _ejecutor, None
    if ejecutor is not None:
        ejecutor.shutdown(wait=False, cancel_futures=True)


ANTIGUEDAD_INTERRUMPIDA_SEGUNDOS = 120


def marcar_interrumpidas(motor: Engine) -> int:
    """Al arrancar: las alertas `pendiente` con más de 2 minutos son de un proceso que murió.

    Pasan a `fallida` ("envío interrumpido"). La antigüedad evita pisar un envío en curso de otro
    proceso. Si la base no responde o falta la tabla, no hace nada y la API arranca igual.
    """
    try:
        with Session(motor) as sesion:
            resultado = sesion.execute(
                update(AlertaStock)
                .where(
                    AlertaStock.estado_envio == "pendiente",
                    AlertaStock.emitida_en
                    < func.now() - timedelta(seconds=ANTIGUEDAD_INTERRUMPIDA_SEGUNDOS),
                )
                .values(estado_envio="fallida", error_envio="envío interrumpido")
            )
            sesion.commit()
            return resultado.rowcount
    except Exception:
        logger.warning("No se pudieron revisar las alertas pendientes al arrancar", exc_info=True)
        return 0


@dataclass(frozen=True)
class ConfigWebhook:
    url: str | None
    secreto: str | None
    timeout: float


def configuracion() -> ConfigWebhook:
    ajustes = get_settings()
    secreto = ajustes.n8n_webhook_secreto
    return ConfigWebhook(
        url=(ajustes.n8n_webhook_url or "").strip() or None,
        secreto=(secreto.get_secret_value() or None) if secreto else None,
        timeout=ajustes.n8n_timeout_segundos,
    )


class ErrorWebhook(Exception):
    """Fallo del envío con un texto breve y seguro: nunca lleva la URL ni el secreto.

    `corte=True` (n8n no contesta o no responde a tiempo): no tiene sentido intentar las demás
    alertas del mismo lote.
    """

    def __init__(self, mensaje: str, corte: bool = False) -> None:
        super().__init__(mensaje)
        self.corte = corte


class _SinRedirecciones(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: ANN002, ANN003
        return None  # una redirección cuenta como error (HTTPError 3xx)


_ABRIDOR = request.build_opener(request.ProxyHandler({}), _SinRedirecciones)


def publicar(url: str, carga: dict, secreto: str | None, timeout: float) -> None:
    """POST JSON a n8n. Éxito solo con 2xx; no sigue redirecciones ni usa proxy del sistema."""
    partes = urlsplit(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise ErrorWebhook("N8N_WEBHOOK_URL no es una URL http o https válida")
    cabeceras = {"Content-Type": "application/json; charset=utf-8"}
    if secreto:
        cabeceras["X-Percha-Secreto"] = secreto
    solicitud = request.Request(
        url, data=json.dumps(carga).encode("utf-8"), headers=cabeceras, method="POST"
    )
    try:
        with _ABRIDOR.open(solicitud, timeout=timeout) as respuesta:
            codigo = respuesta.status
    except HTTPError as error:
        error.close()
        raise ErrorWebhook(f"n8n respondió con HTTP {error.code}") from None
    except TimeoutError:
        raise ErrorWebhook("n8n no respondió a tiempo", corte=True) from None
    except URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise ErrorWebhook("n8n no respondió a tiempo", corte=True) from None
        raise ErrorWebhook("no se pudo conectar con n8n", corte=True) from None
    except (OSError, ValueError):
        raise ErrorWebhook("no se pudo conectar con n8n", corte=True) from None
    if not 200 <= codigo < 300:
        raise ErrorWebhook(f"n8n respondió con HTTP {codigo}")


def _enviar_alertas(motor: Engine, ids: list[int]) -> None:
    corte: str | None = None  # tras un fallo de red, el resto del lote falla sin reintentar
    for alerta_id in ids:
        try:
            corte = _enviar_una(motor, alerta_id, corte) or corte
        except Exception:  # el hilo nunca muere en silencio: la alerta queda marcada
            logger.exception("Falló el envío de la alerta %s", alerta_id)
            try:
                _marcar(motor, alerta_id, "error interno al enviar la alerta")
            except Exception:
                logger.exception("No se pudo marcar la alerta %s", alerta_id)


def _carga(sesion: Session, alerta_id: int) -> dict | None:
    alerta = sesion.scalar(
        select(AlertaStock)
        .where(AlertaStock.id == alerta_id)
        .options(joinedload(AlertaStock.variante).joinedload(Variante.producto))
    )
    if alerta is None or alerta.estado_envio != "pendiente":
        return None
    variante = alerta.variante
    producto: Producto = variante.producto
    return {
        "alerta_id": alerta.id,
        "variante_id": variante.id,
        "sku": variante.sku,
        "producto": producto.nombre,
        "talla": variante.talla,
        "color": variante.color,
        "stock": alerta.stock_al_emitir,
        "stock_minimo": alerta.stock_minimo,
        "emitida_en": alerta.emitida_en.astimezone(ZONA_PANAMA).isoformat(),
    }


def _enviar_una(motor: Engine, alerta_id: int, corte: str | None = None) -> str | None:
    """Envía una alerta. Devuelve el error de red si n8n no contesta (corta el resto del lote)."""
    if corte is not None:
        _marcar(motor, alerta_id, corte)
        return corte
    with Session(motor) as sesion:  # se cierra antes de la llamada HTTP: no retiene la conexión
        carga = _carga(sesion, alerta_id)
    if carga is None:
        return None
    config = configuracion()
    if not config.url:
        _marcar(motor, alerta_id, "N8N_WEBHOOK_URL no está configurada")
        return None
    try:
        publicar(config.url, carga, config.secreto, config.timeout)
    except ErrorWebhook as error:
        _marcar(motor, alerta_id, str(error))
        return str(error) if error.corte else None
    _marcar(motor, alerta_id, None)
    return None


def _texto_breve(texto: str) -> str:
    return re.sub(r"[\x00-\x1f\x7f]", " ", texto)[:ERROR_MAXIMO]


def _marcar(motor: Engine, alerta_id: int, error: str | None) -> None:
    """`enviada` (sin error) o `fallida` (con el motivo). Solo toca una alerta aún `pendiente`."""
    valores = (
        {"estado_envio": "enviada", "error_envio": None}
        if error is None
        else {"estado_envio": "fallida", "error_envio": _texto_breve(error)}
    )
    with Session(motor) as sesion:
        sesion.execute(
            update(AlertaStock)
            .where(AlertaStock.id == alerta_id, AlertaStock.estado_envio == "pendiente")
            .values(enviada_en=func.now() if error is None else None, **valores)
        )
        sesion.commit()


# ---------- Consulta (GET /api/alertas-stock) ----------


def listar_alertas(
    sesion: Session, *, solo_abiertas: bool, pagina: int, tamano: int
) -> tuple[list[AlertaStock], int]:
    condiciones = [AlertaStock.repuesta_en.is_(None)] if solo_abiertas else []
    total = sesion.scalar(select(func.count()).select_from(AlertaStock).where(*condiciones))
    alertas = sesion.scalars(
        select(AlertaStock)
        .where(*condiciones)
        .options(joinedload(AlertaStock.variante).joinedload(Variante.producto))
        .order_by(AlertaStock.emitida_en.desc(), AlertaStock.id.desc())
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(alertas), total
