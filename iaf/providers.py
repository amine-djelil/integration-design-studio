"""Optional provider boundary. No model API calls or implicit credential use."""
from typing import Protocol
from .model import PROVIDER, read_json, validate


class Provider(Protocol):
    def contribute(self, dossier: dict) -> dict:
        """Return a provider/1.0-compatible advisory contribution."""


class NoAI:
    def contribute(self, dossier):
        return {"provider": "none", "model": "none", "prompt_version": "none", "findings": []}


class FileProvider:
    def __init__(self, path):
        self.path = path

    def contribute(self, dossier):
        value = read_json(self.path)
        validate(value, PROVIDER)
        return value
