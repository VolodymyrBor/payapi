import flask
from injection import inject

from payapi.configs.app_configs import AppConfig

blueprint = flask.Blueprint('health', __name__)


@blueprint.get('/health')
@inject(threadsafe=True)
def health(app_config: AppConfig) -> dict[str, str]:
    return {
        'status': 'ok',
        'project': app_config.server.project_name,
    }
