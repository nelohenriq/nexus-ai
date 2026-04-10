"""Dependency Injection Container."""

import inspect
from typing import Any, Callable, Dict, Optional, Type
from dataclasses import dataclass
from enum import Enum


class Lifetime(Enum):
    """Service lifetime."""

    TRANSIENT = "transient"
    SINGLETON = "singleton"
    SCOPED = "scoped"


@dataclass
class ServiceDescriptor:
    """Service descriptor."""

    service_type: Type
    factory: Optional[Callable] = None
    instance: Optional[Any] = None
    lifetime: Lifetime = Lifetime.TRANSIENT


class DIContainer:
    """Simple dependency injection container."""

    def __init__(self):
        self._services: Dict[str, ServiceDescriptor] = {}
        self._singletons: Dict[str, Any] = {}

    def register_singleton(
        self,
        service_type: Type,
        factory: Optional[Callable] = None,
    ) -> None:
        """Register a singleton service."""
        self._services[service_type.__name__] = ServiceDescriptor(
            service_type=service_type,
            factory=factory,
            lifetime=Lifetime.SINGLETON,
        )

    def register_transient(
        self,
        service_type: Type,
        factory: Optional[Callable] = None,
    ) -> None:
        """Register a transient service."""
        self._services[service_type.__name__] = ServiceDescriptor(
            service_type=service_type,
            factory=factory,
            lifetime=Lifetime.TRANSIENT,
        )

    def register_factory(
        self,
        service_type: Type,
        factory: Callable,
    ) -> None:
        """Register a factory function."""
        self._services[service_type.__name__] = ServiceDescriptor(
            service_type=service_type,
            factory=factory,
            lifetime=Lifetime.TRANSIENT,
        )

    def resolve(self, service_type: Type) -> Any:
        """Resolve a service."""
        name = service_type.__name__

        if name not in self._services:
            # Check for built-in types
            if service_type in (str, int, float, bool, list, dict):
                raise ValueError(f"Service {name} not registered")
            return self._autowire(service_type)

        descriptor = self._services[name]

        if descriptor.lifetime == Lifetime.SINGLETON:
            if name not in self._singletons:
                self._singletons[name] = self._create_instance(descriptor)
            return self._singletons[name]

        return self._create_instance(descriptor)

    def _create_instance(self, descriptor: ServiceDescriptor) -> Any:
        """Create an instance."""
        if descriptor.factory:
            return descriptor.factory(self)

        return self._autowire(descriptor.service_type)

    def _autowire(self, service_type: Type) -> Any:
        """Auto-wire dependencies."""
        sig = inspect.signature(service_type)
        kwargs = {}

        for param_name, param in sig.parameters.items():
            if param.default is not inspect.Parameter.empty:
                continue
            if param.annotation is inspect.Parameter.empty:
                continue

            try:
                kwargs[param_name] = self.resolve(param.annotation)
            except (KeyError, TypeError):
                pass

        return service_type(**kwargs)

    def clear(self) -> None:
        """Clear all services."""
        self._services.clear()
        self._singletons.clear()
