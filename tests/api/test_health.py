from payapi import __about__


def test_health_returns_project_name_and_version(client):
    response = client.get('/api/health')

    assert response.status_code == 200
    assert response.json == {'status': 'ok', 'project': 'PayApi', 'version': __about__.__version__}
