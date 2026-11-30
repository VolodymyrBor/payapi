import abc
import http
import uuid
from typing import Self, override

import httpx
import pydantic

from payapi.configs.app_configs import AppConfig
from payapi.configs.payment_provider_configs import PaymentProviderServiceConfig
from payapi.core import errors, logs
from payapi.core.dependency import Scope, scoped_conf_connection_manager
from payapi.core.http_client import HttpClient

from . import models


class PaymentProviderError(errors.ExternalServiceError):
    """The provider didn't answer the charge, so whether the card was charged is unknown"""

    def __init__(self, payment_id: uuid.UUID, reason: str):
        super().__init__('The payment provider is unavailable')
        self.payment_id = payment_id
        self.reason = reason  # Internal details, kept out of the message for the client


class BasePaymentProviderService(logs.LoggerMixin, abc.ABC):
    """Charges cards. Inject this interface, not an implementation.

    Each payment provider is a subclass that provides `_charge`. A charge is logged at INFO and a failure
    at WARNING, under `payapi.payment_provider`, without the card token.
    """

    logger_name = 'payment_provider'

    def charge(self, request: models.ChargeRequest) -> models.Charge:
        """Charge the card. A declined card is a `Charge` with the `declined` status.

        Raises `PaymentProviderError` when the provider doesn't answer.
        """
        try:
            charge = self._charge(request)
        except PaymentProviderError:
            self.logger.warning('Failed to charge payment id %s', request.payment_id)
            raise
        self.logger.info(
            'Charge %s %s for payment id %s: %s', request.amount, request.currency, request.payment_id, charge.status,
        )
        return charge

    @abc.abstractmethod
    def _charge(self, request: models.ChargeRequest) -> models.Charge:
        pass


@scoped_conf_connection_manager(Scope.LIFESPAN, on=[BasePaymentProviderService])
class PaymentProviderService(HttpClient[PaymentProviderServiceConfig], BasePaymentProviderService):
    """Client of the payment provider: `POST /charges` with the card token, amount and currency"""

    @override
    @classmethod
    def from_config(cls, config: AppConfig) -> Self:
        return cls(config.payment_provider_service)

    @override
    def _charge(self, request: models.ChargeRequest) -> models.Charge:
        try:
            response = self.request(
                http.HTTPMethod.POST,
                self.config.charge,
                headers={'Idempotency-Key': str(request.payment_id)},
                json=request.model_dump(mode='json', exclude={'payment_id'}),
            )
            return models.Charge.model_validate_json(response.content)
        except httpx.HTTPError as error:
            raise PaymentProviderError(request.payment_id, str(error)) from error
        except pydantic.ValidationError as error:
            reason = f'invalid answer of the provider ({error.error_count()} errors)'
            raise PaymentProviderError(request.payment_id, reason) from error
