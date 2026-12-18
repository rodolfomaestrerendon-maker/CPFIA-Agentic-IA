import unittest
from pydantic import ValidationError
from src.politicas import evaluar_requisitos_basicos
from src.schemas import SolicitudEntrada
from src.state import crear_estado

BASE = dict(id_dispositivo="1045", numero_usuarios=2, red_configurada=True, longitud_clave=12)

class TestValidacion(unittest.TestCase):
    def test_normal(self):
        estado = crear_estado(SolicitudEntrada.model_validate(BASE), "DEMO")
        self.assertEqual(evaluar_requisitos_basicos(estado), [])
        self.assertFalse(estado["elegible_alta"])
        self.assertNotIn("longitud_clave", estado)

    def test_id_ceros_iniciales(self):
        solicitud = SolicitudEntrada.model_validate({**BASE, "id_dispositivo": "0045"})
        self.assertEqual(solicitud.id_dispositivo, "0045")

    def test_id_malformado(self):
        for identificador in ("12A", "12345", "１２３４", "1234\n", 1045):
            with self.subTest(identificador=identificador):
                with self.assertRaises(ValidationError):
                    SolicitudEntrada.model_validate({**BASE, "id_dispositivo": identificador})

    def test_numero_usuarios(self):
        for numero in (0, -1, 1.5, "2", True):
            with self.subTest(numero=numero):
                with self.assertRaises(ValidationError):
                    SolicitudEntrada.model_validate({**BASE, "numero_usuarios": numero})

    def test_clave_corta(self):
        solicitud = SolicitudEntrada.model_validate({**BASE, "longitud_clave": 7})
        estado = crear_estado(solicitud, "DEMO")
        self.assertIn("LONGITUD_CLAVE_INFERIOR_A_8", evaluar_requisitos_basicos(estado))

    def test_red_faltante(self):
        solicitud = SolicitudEntrada.model_validate({**BASE, "red_configurada": False})
        self.assertIn("RED_NO_CONFIGURADA", evaluar_requisitos_basicos(crear_estado(solicitud, "DEMO")))

    def test_no_admite_secretos(self):
        with self.assertRaises(ValidationError):
            SolicitudEntrada.model_validate({**BASE, "clave_red_local": "DATO_SINTETICO"})

if __name__ == "__main__":
    unittest.main()
