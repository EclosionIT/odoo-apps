from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestEcloEjemplo(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.usuario = new_test_user(
            cls.env, login="eclo_ejemplo_usuario", groups="base.group_user"
        )
        cls.otro_usuario = new_test_user(
            cls.env, login="eclo_ejemplo_otro", groups="base.group_user"
        )
        cls.administrador = new_test_user(
            cls.env, login="eclo_ejemplo_admin", groups="base.group_system"
        )
        cls.Ejemplo = cls.env["eclo.ejemplo"]

    def test_flujo_confirmar(self):
        registro = self.Ejemplo.with_user(self.usuario).create({"name": "Propio"})
        self.assertEqual(registro.user_id, self.usuario)
        self.assertEqual(registro.estado, "borrador")

        registro.action_confirmar()
        self.assertEqual(registro.estado, "confirmado")

        with self.assertRaises(UserError):
            registro.action_confirmar()

    def test_usuario_solo_ve_y_modifica_los_propios(self):
        propio = self.Ejemplo.with_user(self.usuario).create({"name": "Propio"})
        ajeno = self.Ejemplo.with_user(self.otro_usuario).create({"name": "Ajeno"})

        visibles = self.Ejemplo.with_user(self.usuario).search(
            [("id", "in", (propio | ajeno).ids)]
        )
        self.assertEqual(visibles, propio)
        with self.assertRaises(AccessError):
            ajeno.with_user(self.usuario).read(["name"])
        with self.assertRaises(AccessError):
            ajeno.with_user(self.usuario).action_confirmar()

    def test_usuario_no_borra(self):
        propio = self.Ejemplo.with_user(self.usuario).create({"name": "Propio"})
        with self.assertRaises(AccessError):
            propio.with_user(self.usuario).unlink()

    def test_administrador_ve_y_borra_todos(self):
        ajeno = self.Ejemplo.with_user(self.otro_usuario).create({"name": "Ajeno"})
        ajeno.with_user(self.administrador).action_confirmar()
        self.assertEqual(ajeno.estado, "confirmado")
        ajeno.with_user(self.administrador).unlink()
        self.assertFalse(ajeno.exists())

    def test_regla_de_compania(self):
        otra_compania = self.env["res.company"].create({"name": "Compañía de prueba"})
        registro = self.Ejemplo.create(
            {
                "name": "De otra compañía",
                "user_id": self.administrador.id,
                "company_id": otra_compania.id,
            }
        )
        # El administrador no tiene acceso a esa compañía: la restricción por compañía lo oculta.
        self.assertFalse(
            self.Ejemplo.with_user(self.administrador).search([("id", "=", registro.id)])
        )
        with self.assertRaises(AccessError):
            registro.with_user(self.administrador).read(["name"])
