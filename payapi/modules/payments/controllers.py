import collections
import decimal
import uuid
from collections.abc import Iterable
from typing import override

import injection

from payapi.core import errors
from payapi.core.controller import Controller
from payapi.core.database import DatabaseSession, UniqueViolationError
from payapi.core.dependency import Scope
from payapi.modules.cart_total.models import CartTotal
from payapi.modules.cart_total.services import BaseCartTotalService
from payapi.modules.payment_provider.enums import ChargeStatus
from payapi.modules.payment_provider.models import Charge, ChargeRequest
from payapi.modules.payment_provider.services import BasePaymentProviderService
from payapi.modules.shop import db_models as shop_db_models
from payapi.modules.shop import models as shop_models
from payapi.modules.shop.enums import CartStatus
from payapi.modules.shop.tables import CartItemTable, CartTable, UserPaymentMethodTable

from . import db_models, models
from .enums import PaymentStatus
from .tables import PaymentItemTable, PaymentTable

# Messages of the unique constraints a new payment can violate
PAYMENT_CONFLICTS = {
    'uq_payments_cart_id_live': 'The cart already has a pending or succeeded payment',
    'uq_payments_cart_id_idempotency_key': 'A payment with this idempotency key is in progress',
}

type ItemLines = collections.Counter[tuple[uuid.UUID, int, decimal.Decimal]]


@injection.scoped(Scope.REQUEST)
class PaymentController(Controller[models.PaymentRequest, models.PaymentResponse]):
    """Starts the payment of the active cart of a user.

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
    def response(self, request: models.PaymentRequest) -> models.PaymentResponse:
        cart = self._get_cart(request)
        payment = self._find_payment_of_idempotency_key(cart, request)
        if payment is not None:
            return models.PaymentResponse(payment=payment, is_repeated=True)
        if cart.status != CartStatus.ACTIVE:
            raise errors.ConflictError(f'The cart is {cart.status}, not active')
        cart_items = self._get_cart_items(cart)
        payment_method = self._get_payment_method(request)
        total = self._get_total(cart)
        payment = self._start_payment(request, cart, cart_items, payment_method, total)
        charge = self._charge(payment, payment_method)
        return models.PaymentResponse(payment=self._save_result(payment, charge))

    def _get_cart(self, request: models.PaymentRequest) -> shop_models.CartGet:
        cart = self.cart_table.find_one_or_none(
            shop_db_models.CartDb.id == request.cart_id,
            shop_db_models.CartDb.user_id == request.user_id,
        )
        if cart is None:
            msg = 'The cart is not found'
            raise errors.NotFoundError(msg)
        return cart

    def _find_payment_of_idempotency_key(
        self,
        cart: shop_models.CartGet,
        request: models.PaymentRequest,
    ) -> models.PaymentGet | None:
        """The payment that a request with the same idempotency key started.

        A finished payment is answered again as it is. A pending one, whose charge got no answer, is charged again.
        """
        if request.idempotency_key is None:
            return None
        payment = self.payment_table.find_one_or_none(
            db_models.PaymentDb.cart_id == cart.id,
            db_models.PaymentDb.idempotency_key == request.idempotency_key,
        )
        if payment is None:
            return None
        if request.payment_method_id not in {None, payment.payment_method_id}:
            msg = 'The idempotency key was used with another payment method'
            raise errors.UnprocessableError(msg)
        if payment.status == PaymentStatus.PENDING:
            return self._resume_payment(payment)
        return payment

    def _resume_payment(self, payment: models.PaymentGet) -> models.PaymentGet:
        """Charge a pending payment again and save the result.

        The provider charges a payment id once, so this gets the result of the first charge if there was one.
        The cart isn't checked again: the first charge may have succeeded, so even a cart abandoned since
        is checked out when the provider says it is paid.
        """
        payment_method = self.payment_method_table.get(payment.payment_method_id)
        self.session.commit()  # Ends the transaction of the reads: no connection is held while the service answers
        charge = self._charge(payment, payment_method)
        return self._save_result(payment, charge)

    def _get_total(self, cart: shop_models.CartGet) -> CartTotal:
        self.session.commit()  # Ends the transaction of the reads: no connection is held while the service answers
        total = self.cart_total_service.get_total(cart.id)
        if total.amount <= 0:
            msg = 'The cart has nothing to pay for'
            raise errors.UnprocessableError(msg)
        return total

    def _get_cart_items(self, cart: shop_models.CartGet) -> list[shop_models.CartItemGet]:
        cart_items = self.cart_item_table.find_many(shop_db_models.CartItemDb.cart_id == cart.id)
        if not cart_items:
            msg = 'The cart has no items'
            raise errors.UnprocessableError(msg)
        return cart_items

    def _get_payment_method(self, request: models.PaymentRequest) -> shop_models.UserPaymentMethodGet:
        payment_method_db = shop_db_models.UserPaymentMethodDb
        if request.payment_method_id is not None:
            payment_method = self.payment_method_table.find_one_or_none(
                payment_method_db.id == request.payment_method_id,
                payment_method_db.user_id == request.user_id,
            )
            if payment_method is None:
                msg = 'The payment method is not found'
                raise errors.NotFoundError(msg)
            return payment_method
        payment_method = self.payment_method_table.find_one_or_none(
            payment_method_db.user_id == request.user_id,
            payment_method_db.is_default.is_(True),
        )
        if payment_method is None:
            msg = 'The user has no default payment method'
            raise errors.UnprocessableError(msg)
        return payment_method

    def _start_payment(
        self,
        request: models.PaymentRequest,
        cart: shop_models.CartGet,
        cart_items: list[shop_models.CartItemGet],
        payment_method: shop_models.UserPaymentMethodGet,
        total: CartTotal,
    ) -> models.PaymentGet:
        """Commit the pending payment with a snapshot of the cart, if the cart is still what the total was taken of.

        The snapshot must be the items read before the total, and the total must be the amount of the snapshot:
        a cart changed and changed back meanwhile has the same items, but its total is the one of the other items.
        """
        try:
            payment = self.payment_table.insert(
                models.PaymentCreate(
                    cart_id=cart.id,
                    payment_method_id=payment_method.id,
                    amount=total.amount,
                    currency=total.currency,
                    idempotency_key=request.idempotency_key,
                ),
            )
        except UniqueViolationError as error:
            if error.constraint_name not in PAYMENT_CONFLICTS:
                raise
            raise errors.ConflictError(PAYMENT_CONFLICTS[error.constraint_name]) from error
        payment_items = self.payment_item_table.copy_cart_items(payment.id, cart.id)
        if _item_lines(payment_items) != _item_lines(cart_items) or _items_amount(payment_items) != total.amount:
            self.session.rollback()
            msg = 'The cart changed during the payment, confirm it again'
            raise errors.ConflictError(msg)
        self.session.commit()
        return payment

    def _charge(self, payment: models.PaymentGet, payment_method: shop_models.UserPaymentMethodGet) -> Charge:
        """When the provider doesn't answer, whether the card was charged is unknown,
        so the payment stays pending until it is reconciled
        """
        return self.payment_provider.charge(
            ChargeRequest(
                payment_id=payment.id,
                token=payment_method.provider_token,
                amount=payment.amount,
                currency=payment.currency,
            ),
        )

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


def _items_amount(items: Iterable[models.PaymentItemGet]) -> decimal.Decimal:
    return sum((item.quantity * item.unit_price for item in items), decimal.Decimal(0))
