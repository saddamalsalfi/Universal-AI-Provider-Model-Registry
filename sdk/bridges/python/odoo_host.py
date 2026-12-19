from odoo import api, models
from odoo.exceptions import AccessError

from .uaireg_client import Client


class AIService(models.AbstractModel):
    _name = "uaireg.service"
    _description = "Private model gateway"

    @api.model
    def _checked_client(self):
        if not self.env.user.has_group("base.group_system"):
            raise AccessError("AI access denied")
        return Client()

    @api.model
    def available_models(self):
        return self._checked_client().models()

    @api.model
    def ask(self, text):
        return self._checked_client().chat(text)
