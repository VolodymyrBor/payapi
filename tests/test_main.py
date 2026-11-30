import pytest
from injection import find_instance
from injection.exceptions import ScopeUndefinedError

from payapi.main import create_app
from tests.tracking_resources import LifespanResource, RequestResource


@pytest.fixture
def resources_client(app):
    """Client of a test app whose view records the resources resolved during each request."""
    resolved = []
    test_app = create_app()

    @test_app.get('/')
    def view():
        resources = (find_instance(LifespanResource), find_instance(RequestResource))
        assert all(resource.is_connected for resource in resources)
        resolved.append(resources)
        return ''

    return test_app.test_client(), resolved


def test_request_resource_is_closed_after_each_request(resources_client):
    client, resolved = resources_client

    client.get('/')
    client.get('/')

    (_, first_request_resource), (_, second_request_resource) = resolved
    assert first_request_resource is not second_request_resource
    assert not first_request_resource.is_connected
    assert not second_request_resource.is_connected


def test_lifespan_resource_is_shared_between_requests(resources_client):
    client, resolved = resources_client

    client.get('/')
    client.get('/')

    (first_lifespan_resource, _), (second_lifespan_resource, _) = resolved
    assert first_lifespan_resource is second_lifespan_resource
    assert first_lifespan_resource.is_connected


def test_request_resource_is_unavailable_outside_request(app):
    with pytest.raises(ScopeUndefinedError):
        find_instance(RequestResource)
