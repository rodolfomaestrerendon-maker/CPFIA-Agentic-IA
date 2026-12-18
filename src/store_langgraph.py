"""Implementación propia y limitada de BaseStore para el piloto local.
Ofrece get/put/delete/search por namespace; no incluye vectores, TTL ni filtros.
"""
import asyncio
from pathlib import Path
from langgraph.store.base import BaseStore, GetOp, PutOp, SearchOp, Item, SearchItem
from src.store_sqlite import STORE_PATH, conexion, obtener, guardar, buscar

class StoreSQLiteLocal(BaseStore):
    def __init__(self, ruta: Path = STORE_PATH, *, existente=False):
        self.ruta = Path(ruta)
        self.existente = existente
        with conexion(self.ruta, existente=existente):
            pass

    def batch(self, ops):
        resultados = []
        with conexion(self.ruta, existente=self.existente) as c:
            for op in ops:
                if isinstance(op, GetOp):
                    dato = obtener(c, op.namespace, op.key)
                    resultados.append(Item(**dato) if dato is not None else None)
                elif isinstance(op, PutOp):
                    if getattr(op, "ttl", None) is not None:
                        raise NotImplementedError("TTL no soportado por este piloto")
                    guardar(c, op.namespace, op.key, op.value)
                    resultados.append(None)
                elif isinstance(op, SearchOp):
                    if op.query or op.filter:
                        raise NotImplementedError("Solo búsqueda por namespace")
                    registros = buscar(c, op.namespace_prefix, limit=op.limit, offset=op.offset)
                    resultados.append([SearchItem(**d) for d in registros])
                else:
                    raise NotImplementedError("Operación no implementada por el piloto local")
        return resultados

    async def abatch(self, ops):
        return await asyncio.to_thread(self.batch, list(ops))
