"""Secrets Management - Secure storage and retrieval of secrets."""

import os
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass
import json

logger = logging.getLogger(__name__)


@dataclass
class SecretsConfig:
    """Configuration for secrets management."""

    backend: str = "env"
    vault_url: Optional[str] = None
    vault_token: Optional[str] = None
    encryption_key: Optional[str] = None


class SecretsManager:
    """Manage secrets with multiple backend support."""

    def __init__(self, config: Optional[SecretsConfig] = None):
        self.config = config or SecretsConfig()
        self._cache: Dict[str, str] = {}
        self._vault_client = None

        if self.config.backend == "vault":
            self._init_vault()

    def _init_vault(self) -> None:
        """Initialize HashiCorp Vault client."""
        try:
            import hvac

            self._vault_client = hvac.Client(
                url=self.config.vault_url,
                token=self.config.vault_token,
            )
            if not self._vault_client.is_authenticated():
                logger.warning("Vault authentication failed")
                self._vault_client = None
        except ImportError:
            logger.warning("hvac package not installed, falling back to env")
            self.config.backend = "env"

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Get a secret value."""
        if key in self._cache:
            return self._cache[key]

        value = self._fetch_secret(key)
        if value is not None:
            self._cache[key] = value
        return value if value is not None else default

    def _fetch_secret(self, key: str) -> Optional[str]:
        """Fetch secret from configured backend."""
        if self.config.backend == "env":
            return os.environ.get(key)
        elif self.config.backend == "vault" and self._vault_client:
            try:
                response = self._vault_client.secrets.kv.v2.read_secret_version(path=key)
                return response["data"]["data"].get("value")
            except Exception as e:
                logger.warning(f"Failed to fetch secret from Vault: {e}")
                return os.environ.get(key)
        return None

    def set(self, key: str, value: str) -> bool:
        """Set a secret value."""
        if self.config.backend == "env":
            os.environ[key] = value
            self._cache[key] = value
            return True
        elif self.config.backend == "vault" and self._vault_client:
            try:
                self._vault_client.secrets.kv.v2.create_or_update_secret(
                    path=key,
                    secret={"value": value},
                )
                self._cache[key] = value
                return True
            except Exception as e:
                logger.error(f"Failed to set secret in Vault: {e}")
                return False
        return False

    def delete(self, key: str) -> bool:
        """Delete a secret."""
        self._cache.pop(key, None)

        if self.config.backend == "env":
            os.environ.pop(key, None)
            return True
        elif self.config.backend == "vault" and self._vault_client:
            try:
                self._vault_client.secrets.kv.v2.delete_metadata_and_all_versions(path=key)
                return True
            except Exception as e:
                logger.error(f"Failed to delete secret from Vault: {e}")
                return False
        return False

    def clear_cache(self) -> None:
        """Clear the secrets cache."""
        self._cache.clear()

    def health_check(self) -> Dict[str, Any]:
        """Check secrets backend health."""
        status = {
            "backend": self.config.backend,
            "cache_size": len(self._cache),
        }

        if self.config.backend == "vault":
            status["vault_connected"] = self._vault_client is not None
            if self._vault_client:
                status["vault_authenticated"] = self._vault_client.is_authenticated()

        return status
