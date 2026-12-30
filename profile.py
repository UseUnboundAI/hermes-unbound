"""OpenAI-compatible Unbound AI chat, scoped to the active Hermes profile."""

from hashlib import sha256
from threading import RLock
from time import monotonic

import httpx
from hermes_sdk.providers import ProviderProfile

from .pricing import usage_cost

BASE = "https://api.useunbound.ai/v1"
KEY = "UNBOUND_API_KEY"
EFFORTS = ("minimal", "low", "medium", "high")


def _chat_models(payload):
    rows = payload["data"]
    if not isinstance(rows, list):
        raise ValueError("Expected a model list")
    for row in rows:
        if not isinstance(row, dict) or row.get("simulated"):
            continue
        model = row.get("id")
        operations = row.get("operations")
        if not isinstance(model, str) or not model or not model.isprintable() or any(c.isspace() for c in model):
            continue
        if not isinstance(operations, list) or "chat" not in operations:
            continue
        caps = row.get("capabilities")
        if not isinstance(caps, dict):
            continue
        yield model, row


def _capabilities(row):
    caps = row["capabilities"]
    inputs = row.get("input_modalities")
    facts = {
        "max_tokens_param": "max_tokens",
        "supports_tools": caps.get("tools") is True,
        "supports_vision": caps.get("vision") is True and isinstance(inputs, list) and "image" in inputs,
        "supports_reasoning": caps.get("reasoning") is True,
    }
    context = row.get("context_length")
    if type(context) is int and context > 0:
        facts["context_window"] = context
    return facts


class UnboundProfile(ProviderProfile):
    def __init__(self, read_secret):
        super().__init__(
            name="unbound",
            display_name="Unbound AI",
            description="Unbound AI — use your own API key",
            signup_url="https://useunbound.ai/settings/api/keys?utm_source=hermes-agent&utm_medium=plugin&utm_campaign=unbound&utm_content=setup",
            auth_type="api_key",
            env_vars=(KEY,),
            secret_env_vars=(KEY,),
            base_url=BASE,
            hostnames=("api.useunbound.ai",),
            api_mode="chat_completions",
            supports_streaming=True,
            forwards_max_tokens=True,
            setup_reasoning_efforts=self._efforts,
        )
        self._read_secret = read_secret
        self._catalog_lock = RLock()
        self.invalidate_catalog_cache()

    def invalidate_catalog_cache(self):
        with self._catalog_lock:
            self._fingerprint = None
            self._expires = 0
            self._rows = {}
            self.model_capabilities = {}

    def _catalog(self, api_key=None, base_url=None, timeout=8.0):
        if (base_url or BASE).rstrip("/") != BASE:
            return None
        key = api_key or self._read_secret(KEY)
        with self._catalog_lock:
            return self._load(key, timeout)

    def _load(self, key, timeout):
        if not key:
            self.invalidate_catalog_cache()
            return None
        fingerprint = sha256(key.encode()).digest()
        if fingerprint == self._fingerprint and monotonic() < self._expires:
            return self._rows
        self.invalidate_catalog_cache()
        try:
            response = httpx.get(
                BASE + "/models",
                headers={"Authorization": f"Bearer {key}"},
                timeout=timeout,
                follow_redirects=False,
            )
            response.raise_for_status()
            rows = dict(_chat_models(response.json()))
            facts = {model: _capabilities(row) for model, row in rows.items()}
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return None
        self._rows = rows
        self.model_capabilities = facts
        self._fingerprint = fingerprint
        self._expires = monotonic() + 300
        return rows

    def fetch_models(self, *, api_key=None, base_url=None, timeout=8.0):
        rows = self._catalog(api_key, base_url, timeout)
        if rows is None:
            return None
        # The agent needs streaming and tool calls. Keep metadata for other
        # chat IDs so an explicit selection still has accurate capabilities.
        return [model for model, row in rows.items()
                if row["capabilities"].get("tools") is True
                and row["capabilities"].get("streaming") is True]

    def probe_models(self, *, base_url, api_key=None, timeout=5.0):
        ids = self.fetch_models(api_key=api_key, base_url=base_url, timeout=timeout)
        return ids, BASE + "/models", BASE

    def live_context_length(self, model, *, api_key="", base_url=""):
        rows = self._catalog(api_key, base_url)
        if rows and model in rows:
            return _capabilities(rows[model]).get("context_window")
        return None

    def get_model_context_length(self, model):
        return self.live_context_length(model)

    def _efforts(self, model):
        row = (self._catalog() or {}).get(model)
        return EFFORTS if row and row["capabilities"].get("reasoning") is True else ()

    def build_api_kwargs_extras(self, *, model=None, reasoning_config=None, **context):
        config = reasoning_config or {}
        effort = config.get("effort")
        if config.get("enabled") is not False and effort and effort in self._efforts(model):
            return {}, {"reasoning_effort": effort}
        return {}, {}

    def max_tokens_param(self, *, base_url, model=""):
        return "max_tokens"

    def get_usage_cost(self, model, usage):
        def get_pricing():
            return (self._catalog() or {}).get(model, {}).get("pricing")

        return usage_cost(usage, get_pricing)
