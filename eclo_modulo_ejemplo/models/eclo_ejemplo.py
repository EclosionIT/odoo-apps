from odoo import fields, models
from odoo.exceptions import UserError


class EcloEjemplo(models.Model):
    _name = "eclo.ejemplo"
    _description = "Registro de ejemplo"
    _order = "id desc"

    name = fields.Char(string="Nombre", required=True)
    descripcion = fields.Text(string="Descripción")
    active = fields.Boolean(string="Activo", default=True)
    estado = fields.Selection(
        [("borrador", "Borrador"), ("confirmado", "Confirmado")],
        string="Estado",
        default="borrador",
        required=True,
    )
    user_id = fields.Many2one(
        "res.users",
        string="Responsable",
        required=True,
        default=lambda self: self.env.user,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Compañía",
        required=True,
        default=lambda self: self.env.company,
    )

    def action_confirmar(self):
        """Pasa los registros de borrador a confirmado.

        No usa sudo(): la escritura pasa por los permisos de ir.access, así que solo confirma quien puede
        modificar el registro (su responsable o un administrador).
        """
        for registro in self:
            if registro.estado != "borrador":
                raise UserError(
                    self.env._("Solo se pueden confirmar registros en borrador: %s", registro.name)
                )
        self.write({"estado": "confirmado"})
        return True
