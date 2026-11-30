import flask

from . import errors, health, payments

blueprint = flask.Blueprint('api', __name__, url_prefix='/api')
blueprint.register_blueprint(health.blueprint)
blueprint.register_blueprint(payments.blueprint)
errors.register_error_handlers(blueprint)
