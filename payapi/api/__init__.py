import http

import flask

from payapi.core.controller import ControllerError

from . import health, payments

blueprint = flask.Blueprint('api', __name__, url_prefix='/api')
blueprint.register_blueprint(health.blueprint)
blueprint.register_blueprint(payments.blueprint)


@blueprint.errorhandler(ControllerError)
def controller_error_response(error: ControllerError) -> tuple[dict[str, str], http.HTTPStatus]:
    return {'detail': str(error)}, error.status
