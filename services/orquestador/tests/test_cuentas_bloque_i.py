from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import importlib.util
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db import Base, sesion
from app.main import app
from app.modelos import Cuenta
from app.seguridad import DELEGACIONES, PUESTOS
import app.tramite as tramite


class CuentasBloqueI(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.engine = create_engine(
            f"sqlite:///{Path(self.tmp.name) / 'cuentas.sqlite'}",
            connect_args={"check_same_thread": False, "timeout": 30},
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

        def db_prueba():
            with self.Session() as db:
                yield db

        app.dependency_overrides[sesion] = db_prueba
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.tmp.cleanup()

    def post(self, ruta, cuerpo, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self.client.post(f"/api/tramite/v1{ruta}", json=cuerpo, headers=headers)

    def cuenta(self, correo="uno@example.test"):
        return {"nombre": "Persona", "correo": correo, "password": "clave123"}

    def arranque(self):
        respuesta = self.post("/cuentas/super-admin", self.cuenta("admin@example.test"))
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        return respuesta.json()["token"]

    def crear_personal(self, token, puesto="convocatorias", correo="personal@example.test", delegacion=None):
        return self.post("/cuentas", {**self.cuenta(correo), "puesto": puesto, "delegacion": delegacion}, token)

    def cambiar(self, token, cuenta_id, cambios):
        return self.client.patch(f"/api/tramite/v1/cuentas/{cuenta_id}", json=cambios,
                                 headers={"Authorization": f"Bearer {token}"})

    def ingresar(self, correo, clase, password="clave123"):
        return self.post("/sesion", {"correo": correo, "clase": clase, "password": password})

    def test_solicitante_registro_sesion_duplicados_y_separacion(self):
        self.assertEqual(self.post("/cuentas/solicitante", {**self.cuenta(), "password": "corta"}).status_code, 422)
        self.assertEqual(self.post("/cuentas/solicitante", {**self.cuenta(), "nombre": " "}).status_code, 422)
        self.assertEqual(self.post("/cuentas/solicitante", {**self.cuenta(), "correo": " "}).status_code, 422)
        solicitante = self.post("/cuentas/solicitante", self.cuenta())
        self.assertEqual(solicitante.status_code, 200)
        self.assertEqual(self.ingresar("uno@example.test", "solicitante").json()["id"], solicitante.json()["id"])
        self.assertEqual(self.ingresar("uno@example.test", "solicitante", "incorrecta").status_code, 401)
        self.assertEqual(self.post("/cuentas/solicitante", self.cuenta("UNO@example.test")).status_code, 409)
        token = self.arranque()
        personal = self.crear_personal(token, correo="uno@example.test")
        self.assertEqual(personal.status_code, 200)
        self.assertNotEqual(personal.json()["id"], solicitante.json()["id"])
        self.assertEqual(self.ingresar("uno@example.test", "personal").json()["id"], personal.json()["id"])
        self.assertEqual(self.crear_personal(token, correo="UNO@example.test").status_code, 409)
        with self.Session.begin() as db:
            db.get(Cuenta, solicitante.json()["id"]).activo = False
        self.assertEqual(self.ingresar("uno@example.test", "solicitante").status_code, 403)
        primero_personal = self.crear_personal(token, correo="otro@example.test")
        self.assertEqual(primero_personal.status_code, 200)
        self.assertEqual(self.post("/cuentas/solicitante", self.cuenta("otro@example.test")).status_code, 200)

    def test_arranque_una_cuenta_y_permisos(self):
        self.assertFalse(self.client.get("/api/tramite/v1/arranque").json()["hay_super_admin"])
        self.assertEqual(self.post("/cuentas/super-admin", {**self.cuenta(), "password": "breve"}).status_code, 422)
        token = self.arranque()
        self.assertTrue(self.client.get("/api/tramite/v1/arranque").json()["hay_super_admin"])
        self.assertEqual(self.post("/cuentas/super-admin", self.cuenta("otra@example.test")).status_code, 409)
        headers = {"Authorization": f"Bearer {token}"}
        self.assertEqual(self.client.post("/api/tramite/v1/convocatorias", json={}, headers=headers).status_code, 403)
        self.assertEqual(self.client.post(
            "/api/tramite/v1/comite/solicitudes/1/resolucion", headers=headers,
            data={"resultado": "aprobada", "numero_sesion": "1", "acuerdo": "1", "fecha_resolucion": "2026-01-01", "motivo": "motivo"},
            files={"archivo": ("acuerdo.pdf", b"%PDF-1.4", "application/pdf")},
        ).status_code, 403)
        self.assertEqual(self.client.post(
            "/api/tramite/v1/solicitudes/1/dictamen-juridico", headers=headers,
            data={"procede": "procedente"}, files={"archivo": ("dictamen.pdf", b"%PDF-1.4", "application/pdf")},
        ).status_code, 403)
        self.assertEqual(self.client.get("/api/tramite/v1/finanzas/entregas", headers=headers).status_code, 403)
        self.assertEqual(self.client.post(
            "/api/tramite/v1/finanzas/entregas/1", headers=headers,
            data={"fecha": "2026-01-01", "tipo": "Entrega", "monto": "1"},
        ).status_code, 403)
        for accion in ("comprobante", "correccion"):
            self.assertEqual(self.client.post(
                f"/api/tramite/v1/solicitudes/1/{accion}", json={}, headers=headers,
            ).status_code, 403)

    def test_arranque_con_correo_de_personal_ya_existente(self):
        with self.Session.begin() as db:
            db.add(Cuenta(nombre="Personal", correo="uno@example.test", password_hash="x", clase="personal", puesto="comite"))
        self.assertEqual(self.post("/cuentas/super-admin", self.cuenta()).status_code, 409)

    def test_arranque_concurrente(self):
        barrera = Barrier(2)
        original = tramite.hay_super_admin

        def simultaneo(db):
            resultado = original(db)
            barrera.wait(timeout=10)
            return resultado

        def alta(correo):
            with TestClient(app) as cliente:
                return cliente.post("/api/tramite/v1/cuentas/super-admin", json=self.cuenta(correo)).status_code

        # Solo sincroniza las comprobaciones previas; la comprobación tras rollback no espera.
        llamadas = iter(range(2))
        def primera_comprobacion(db):
            try:
                next(llamadas)
            except StopIteration:
                return original(db)
            return simultaneo(db)

        with patch.object(tramite, "hay_super_admin", primera_comprobacion):
            with ThreadPoolExecutor(max_workers=2) as pool:
                estados = list(pool.map(alta, ["a@example.test", "b@example.test"]))
        self.assertEqual(sorted(estados), [200, 409])
        with self.Session() as db:
            self.assertEqual(len(db.scalars(select(Cuenta).where(Cuenta.puesto == "super_admin")).all()), 1)

    def test_puestos_y_delegaciones(self):
        token = self.arranque()
        self.assertEqual(len(PUESTOS), 12)
        self.assertEqual(len(DELEGACIONES), 9)
        for puesto in sorted(PUESTOS - {"delegacion"}):
            respuesta = self.crear_personal(token, puesto, f"{puesto}@example.test", "Toluca")
            self.assertEqual(respuesta.status_code, 200, respuesta.text)
            self.assertIsNone(respuesta.json()["delegacion"])
            self.assertEqual(self.ingresar(f"{puesto}@example.test", "personal").json()["puesto"], puesto)
        for indice, delegacion in enumerate(sorted(DELEGACIONES)):
            respuesta = self.crear_personal(token, "delegacion", f"delegacion{indice}@example.test", delegacion)
            self.assertEqual(respuesta.status_code, 200, respuesta.text)
            self.assertEqual(respuesta.json()["delegacion"], delegacion)
        for delegacion in (None, "Inexistente"):
            self.assertEqual(self.crear_personal(token, "delegacion", "invalida@example.test", delegacion).status_code, 422)
        for puesto in ("super_admin", "inexistente"):
            self.assertEqual(self.crear_personal(token, puesto, "invalida@example.test").status_code, 422)

    def test_cambios_acceso_y_autorizacion(self):
        token = self.arranque()
        personal = self.crear_personal(token).json()
        ident = personal["id"]
        sesion_personal = self.ingresar(personal["correo"], "personal").json()["token"]
        solicitante = self.post("/cuentas/solicitante", self.cuenta()).json()["token"]
        for ajeno in (sesion_personal, solicitante):
            self.assertEqual(self.crear_personal(ajeno, correo="no@example.test").status_code, 403)
            self.assertEqual(self.cambiar(ajeno, ident, {"activo": False}).status_code, 403)
        self.assertEqual(self.cambiar(token, ident, {"puesto": "delegacion"}).status_code, 422)
        self.assertEqual(self.cambiar(token, ident, {"puesto": "delegacion", "delegacion": "Toluca"}).status_code, 200)
        self.assertEqual(self.ingresar(personal["correo"], "personal").json()["puesto"], "delegacion")
        self.assertIsNone(self.cambiar(token, ident, {"puesto": "comite"}).json()["delegacion"])
        self.assertEqual(self.cambiar(token, ident, {"activo": False}).status_code, 200)
        self.assertEqual(self.ingresar(personal["correo"], "personal").status_code, 403)
        headers = {"Authorization": f"Bearer {sesion_personal}"}
        self.assertEqual(self.client.get("/api/tramite/v1/yo", headers=headers).status_code, 403)
        self.assertEqual(self.client.get("/api/tramite/v1/programas", headers=headers).status_code, 403)
        self.assertEqual(self.cambiar(token, ident, {"activo": True}).status_code, 200)
        self.assertEqual(self.ingresar(personal["correo"], "personal").status_code, 200)

    def test_migracion_asegura_y_revierte_indice(self):
        ruta = Path(__file__).resolve().parents[1] / "alembic/versions/20261206_0004_arranque_unico.py"
        spec = importlib.util.spec_from_file_location("migracion_arranque", ruta)
        migracion = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migracion)
        engine = create_engine("sqlite://")
        with engine.begin() as conexion:
            conexion.execute(text("CREATE TABLE cuenta (id INTEGER PRIMARY KEY, clase TEXT NOT NULL, puesto TEXT)"))
            operaciones = Operations(MigrationContext.configure(conexion))
            with patch.object(migracion, "op", operaciones):
                migracion.upgrade()
                conexion.execute(text("INSERT INTO cuenta (clase, puesto) VALUES ('personal', 'super_admin')"))
                with self.assertRaises(IntegrityError):
                    conexion.execute(text("INSERT INTO cuenta (clase, puesto) VALUES ('personal', 'super_admin')"))
                migracion.downgrade()
                conexion.execute(text("INSERT INTO cuenta (clase, puesto) VALUES ('personal', 'super_admin')"))
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
