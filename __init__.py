"""Hermes publishes this SDK factory's profile through register_provider."""

from hermes_sdk import ModelServices, Plugin

from .profile import UnboundProfile

plugin = Plugin()


def create_profile(services: ModelServices) -> UnboundProfile:
    return UnboundProfile(services.secrets.get)


plugin.model_provider(create_profile)
