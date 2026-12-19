import frappe

from .uaireg_client import Client


@frappe.whitelist(methods=["POST"])
def ask(text):
    frappe.only_for("System Manager")
    return Client().chat(text)


@frappe.whitelist(methods=["GET"])
def models():
    frappe.only_for("System Manager")
    return Client().models()
