import collections
import decimal
import http
import uuid
from collections.abc import Iterable
from typing import override

import injection

from payapi.core.controller import Controller, ControllerError
from payapi.core.database import DatabaseSession, UniqueViolationError
from payapi.core.dependency import Scope
from payapi.modules.cart_total.models import CartTotal
from payapi.modules.cart_total.services import BaseCartTotalService, CartTotalError
from payapi.modules.payment_provider.enums import ChargeStatus
from payapi.modules.payment_provider.models import Charge, ChargeRequest
from payapi.modules.payment_provider.services import BasePaymentProviderService, PaymentProviderError
from payapi.modules.shop import db_models as shop_db_models
from payapi.modules.shop import models as shop_models
from payapi.modules.shop.enums import CartStatus
from payapi.modules.shop.tables import CartItemTable, CartTable, UserPaymentMethodTable

from . import models
from .enums import PaymentStatus
from .tables import PaymentItemTable, PaymentTable

LIVE_PAYMENT_CONSTRAINT = 'uq_payments_cart_id_live'  # At most one pending or succeeded payment per cart

type ItemLines = collections.Counter[tuple[uuid.UUID, int, decimal.Decimal]]


@injection.scoped(Scope.REQUEST)
class PaymentController(Controller[models.PaymentRequest, models.PaymentGet]):
    """Starts the payment of the active cart of a user, as `PAYMENT_FLOW.md` describes.

    The pending payment is committed before the card is charged, so a charge always has a record,
    even if the process dies before the result is saved. It is committed with a snapshot of the cart items,
    which is what it pays for: the cart is never locked, and changes to it after that don't change the payment.
    """

    def __init__(
        self,
        db_session: DatabaseSession,
        cart_table: CartTable,
        cart_item_table: CartItemTable,
        payment_method_table: UserPaymentMethodTable,
        payment_table: PaymentTable,
        payment_item_table: PaymentItemTable,
        cart_total_service: BaseCartTotalService,
        payment_provider: BasePaymentProviderService,
    ):
        self.session = db_session.session
        self.cart_table = cart_table
        self.cart_item_table = cart_item_table
        self.payment_method_table = payment_method_table
        self.payment_table = payment_table
        self.payment_item_table = payment_item_table
        self.cart_total_service = cart_total_service
        self.payment_provider = payment_provider

    @override
    def response(self, request: models.PaymentRequest) -> models.PaymentGet:
        cart = self._get_active_cart(request)
        cart_items = self._get_cart_items(cart)
        payment_method = self._get_payment_method(request)
        total = self._get_total(cart)
        payment = self._start_payment(cart, cart_items, payment_method, total)
        charge = self._charge(payment, payment_method)
        return self._save_result(payment, charge)

    def _get_active_cart(self, request: models.PaymentRequest) -> shop_models.CartGet:
        cart = self.cart_table.find_one_or_none(
            shop_db_models.CartDb.id == request.cart_id,
            shop_db_models.CartDb.user_id == request.user_id,
        )
        if cart is None:
            raise ControllerError(http.HTTPStatus.NOT_FOUND, 'The cart is not found')
        if cart.status != CartStatus.ACTIVE:
            raise ControllerError(http.HTTPStatus.CONFLICT, f'The cart is {cart.status}, not active')
        return cart

    def _get_cart_items(self, cart: shop_models.CartGet) -> list[shop_models.CartItemGet]:
        cart_items = self.cart_item_table.find_many(shop_db_models.CartItemDb.cart_id == cart.id)
        if not cart_items:
            raise ControllerError(http.HTTPStatus.UNPROCESSABLE_ENTITY, 'The cart has no items')
        return cart_items

    def _get_payment_method(self, request: models.PaymentRequest) -> shop_models.UserPaymentMethodGet:
        payment_method_db = shop_db_models.UserPaymentMethodDb
        if request.payment_method_id is not None:
            payment_method = self.payment_method_table.find_one_or_none(
                payment_method_db.id == request.payment_method_id,
                payment_method_db.user_id == request.user_id,
            )
            if payment_method is None:
                raise ControllerError(http.HTTPStatus.NOT_FOUND, 'The payment method is not found')
            return payment_method
        payment_method = self.payment_method_table.find_one_or_none(
            payment_method_db.user_id == request.user_id,
            payment_method_db.is_default.is_(True),
        )
        if payment_method is None:
            raise ControllerError(http.HTTPStatus.UNPROCESSABLE_ENTITY, 'The user has no default payment method')
        return payment_method

    def _get_total(self, cart: shop_models.CartGet) -> CartTotal:
        try:
            return self.cart_total_service.get_total(cart.id)
        except CartTotalError as error:
            raise ControllerError(http.HTTPStatus.BAD_GATEWAY, 'The total of the cart is unavailable') from error

    def _start_payment(
        self,
        cart: shop_models.CartGet,
        cart_items: list[shop_models.CartItemGet],
        payment_method: shop_models.UserPaymentMethodGet,
        total: CartTotal,
    ) -> models.PaymentGet:
        """Commit the pending payment with a snapshot of the cart, if the cart is still what the total was taken of"""
        try:
            payment = self.payment_table.insert(
                models.PaymentCreate(
                    cart_id=cart.id,
                    payment_method_id=payment_method.id,
                    amount=total.amount,
                    currency=total.currency,
                ),
            )
        except UniqueViolationError as error:
            if error.constraint_name != LIVE_PAYMENT_CONSTRAINT:
                raise
            raise ControllerError(
                http.HTTPStatus.CONFLICT,
                'The cart already has a pending or succeeded payment',
            ) from error
        payment_items = self.payment_item_table.copy_cart_items(payment.id, cart.id)
        if _item_lines(payment_items) != _item_lines(cart_items):
            self.session.rollback()
            raise ControllerError(http.HTTPStatus.CONFLICT, 'The cart changed during the payment, confirm it again')
        self.session.commit()
        return payment

    def _charge(self, payment: models.PaymentGet, payment_method: shop_models.UserPaymentMethodGet) -> Charge:
        try:
            return self.payment_provider.charge(
                ChargeRequest(
                    payment_id=payment.id,
                    token=payment_method.provider_token,
                    amount=payment.amount,
                    currency=payment.currency,
                ),
            )
        except PaymentProviderError as error:
            # Whether the card was charged is unknown: the payment stays pending until it is reconciled
            raise ControllerError(http.HTTPStatus.BAD_GATEWAY, 'The payment provider is unavailable') from error

    def _save_result(self, payment: models.PaymentGet, charge: Charge) -> models.PaymentGet:
        """Save the payment and the cart in one transaction, so they never disagree"""
        if charge.status == ChargeStatus.SUCCEEDED:
            payment = self.payment_table.update(
                payment.id,
                models.PaymentUpdate(status=PaymentStatus.SUCCEEDED, provider_payment_id=charge.id),
            )
            self.cart_table.update(payment.cart_id, shop_models.CartUpdate(status=CartStatus.CHECKED_OUT))
        else:
            payment = self.payment_table.update(
                payment.id,
                models.PaymentUpdate(
                    status=PaymentStatus.FAILED,
                    provider_payment_id=charge.id,
                    failure_reason=charge.failure_reason,
                ),
            )
        self.session.commit()
        self.logger.info('Payment id %s: %s', payment.id, payment.status)
        return payment


def _item_lines(items: Iterable[shop_models.CartItemGet | models.PaymentItemGet]) -> ItemLines:
    """What the items are, whatever their order: a product can be in a cart more than once"""
    return collections.Counter((item.product_id, item.quantity, item.unit_price) for item in items)
