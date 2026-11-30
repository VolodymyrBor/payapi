import http

import flask
from flask_pydantic import validate
from injection import inject

from payapi.modules.payments.controllers import PaymentController
from payapi.modules.payments.enums import PaymentStatus
from payapi.modules.payments.models import PaymentGet, PaymentRequest

blueprint = flask.Blueprint('payments', __name__)


@blueprint.post('/payments')
@inject(threadsafe=True)
@validate()
def start_payment(body: PaymentRequest, payment_controller: PaymentController) -> tuple[PaymentGet, http.HTTPStatus]:
    """Pay for the active cart of a user: 201 when the card is charged, 402 when it is declined"""
    payment = payment_controller.response(body)
    if payment.status == PaymentStatus.SUCCEEDED:
        return payment, http.HTTPStatus.CREATED
    return payment, http.HTTPStatus.PAYMENT_REQUIRED
