from typing import override

import injection

from payapi.core.profiles import Profile

from . import models
from .enums import ChargeStatus
from .services import BasePaymentProviderService, PaymentProviderError

DECLINED_TOKEN_MARK = 'declined'  # A token containing it is declined, e.g. `tok_test_declined`
UNAVAILABLE_TOKEN_MARK = 'unavailable'  # A token containing it gets no answer, e.g. `tok_test_unavailable`


@injection.mod(Profile.MOCKED).singleton(on=BasePaymentProviderService)
class MockPaymentProviderService(BasePaymentProviderService):
    """Charges in the app, with an outcome chosen by the card token, so tests and demos can pick it.

    The charge id is derived from the payment id, so charging a payment again gives the same charge, like
    a real provider with an `Idempotency-Key`.
    """

    @override
    def _charge(self, request: models.ChargeRequest) -> models.Charge:
        if UNAVAILABLE_TOKEN_MARK in request.token:
            raise PaymentProviderError(request.payment_id, 'the mock provider is unavailable')
        charge_id = f'mock_ch_{request.payment_id.hex}'
        if DECLINED_TOKEN_MARK in request.token:
            return models.Charge(id=charge_id, status=ChargeStatus.DECLINED, failure_reason='card_declined')
        return models.Charge(id=charge_id, status=ChargeStatus.SUCCEEDED)
