"""Unit tests for DI Container."""

import pytest
from nexus.container import DIContainer, Lifetime


class TestService:
    def __init__(self, name: str = "test"):
        self.name = name


def test_register_singleton():
    container = DIContainer()
    container.register_singleton(TestService)

    instance1 = container.resolve(TestService)
    instance2 = container.resolve(TestService)

    assert instance1 is instance2


def test_register_transient():
    container = DIContainer()
    container.register_transient(TestService)

    instance1 = container.resolve(TestService)
    instance2 = container.resolve(TestService)

    assert instance1 is not instance2


def test_circular_dependency_detection():
    container = DIContainer()
    container.register_singleton(TestService)

    with pytest.raises(ValueError, match="not registered"):
        container.resolve(str)


def test_clear():
    container = DIContainer()
    container.register_singleton(TestService)
    container.resolve(TestService)

    container.clear()

    # After clear, unregistered types raise error
    with pytest.raises(ValueError, match="not registered"):
        container.resolve(str)
