import http

import flask
from flask_pydantic import validate
from injection import inject

from payapi.core import errors
from payapi.core.annotations import IDEMPOTENCY_KEY_MAX_LENGTH
from payapi.modules.payments.controllers import PaymentController
from payapi.modules.payments.enums import PaymentStatus
from payapi.modules.payments.models import PaymentGet, PaymentRequest

blueprint = flask.Blueprint('payments', __name__)

IDEMPOTENCY_KEY_HEADER = 'Idempotency-Key'


@blueprint.post('/payments')
@inject(threadsafe=True)
@validate()
def start_payment(body: PaymentRequest, payment_controller: PaymentController) -> tuple[PaymentGet, http.HTTPStatus]:
    """Pay for the active cart of a user: 201 when the card is charged, 402 when it is declined.

    A request repeated with the same `Idempotency-Key` header gets the payment it started: 200 instead of 201,
    since this request created nothing, and 402 again when it was declined.
    """
    # flask-pydantic doesn't validate headers. An empty key is no key.
    idempotency_key = flask.request.headers.get(IDEMPOTENCY_KEY_HEADER)
    if idempotency_key:
        if len(idempotency_key) > IDEMPOTENCY_KEY_MAX_LENGTH:
            msg = f'The {IDEMPOTENCY_KEY_HEADER} header is longer than {IDEMPOTENCY_KEY_MAX_LENGTH} characters'
            raise errors.InvalidRequestError(msg)
        if body.idempotency_key not in {None, idempotency_key}:
            msg = f'The {IDEMPOTENCY_KEY_HEADER} header and `idempotency_key` of the body are different'
            raise errors.InvalidRequestError(msg)
        body = body.model_copy(update={'idempotency_key': idempotency_key})
    response = payment_controller.response(body)
    if response.payment.status != PaymentStatus.SUCCEEDED:
        return response.payment, http.HTTPStatus.PAYMENT_REQUIRED
    if response.is_repeated:
        return response.payment, http.HTTPStatus.OK
    return response.payment, http.HTTPStatus.CREATED
