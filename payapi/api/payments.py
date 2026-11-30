import http

import flask
from flask_pydantic import validate
from injection import inject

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

    A request repeated with the same `Idempotency-Key` header gets the answer of the payment it started.
    """
    # flask-pydantic doesn't validate headers. An empty key is no key.
    idempotency_key = flask.request.headers.get(IDEMPOTENCY_KEY_HEADER) or None
    payment = payment_controller.response(body.model_copy(update={'idempotency_key': idempotency_key}))
    if payment.status == PaymentStatus.SUCCEEDED:
        return payment, http.HTTPStatus.CREATED
    return payment, http.HTTPStatus.PAYMENT_REQUIRED
