import flask

from . import health

blueprint = flask.Blueprint('api', __name__, url_prefix='/api')
blueprint.register_blueprint(health.blueprint)
