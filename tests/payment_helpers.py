"""Run `PaymentController` and read what it saved, each in its own request scope, as separate requests would"""

import decimal
import uuid

import injection
import pytest
import sqlalchemy

from payapi.core import errors
from payapi.core.database import Database
from payapi.main import request_scope
from payapi.modules.cart_total.services import BaseCartTotalService
from payapi.modules.payments.controllers import PaymentController
from payapi.modules.payments.db_models import PaymentDb, PaymentItemDb
from payapi.modules.payments.enums import PaymentStatus
from payapi.modules.payments.models import PaymentGet, PaymentRequest
from payapi.modules.payments.tables import PaymentItemTable, PaymentTable
from payapi.modules.shop import models
from payapi.modules.shop.enums import CartStatus
from payapi.modules.shop.tables import CartTable


def handle(request: PaymentRequest, total_service: BaseCartTotalService | None = None) -> PaymentGet:
    """The payment the controller answers with, using the injected cart total service or `total_service`"""
    with request_scope():
        controller = injection.get_instance(PaymentController)
        if total_service is not None:
            controller.cart_total_service = total_service
        return controller.response(request).payment


def rejection(request: PaymentRequest, total_service: BaseCartTotalService | None = None) -> type[errors.AppError]:
    """The kind of error the request is rejected with"""
    with pytest.raises(errors.AppError) as error:
        handle(request, total_service)
    return type(error.value)


def cart_status(cart_id: uuid.UUID) -> CartStatus:
    with request_scope():
        return injection.get_instance(CartTable).get(cart_id).status


def set_cart_status(cart_id: uuid.UUID, status: CartStatus):
    with request_scope():
        injection.get_instance(CartTable).update(cart_id, models.CartUpdate(status=status))
        injection.get_instance(CartTable).session.commit()


def payment_statuses(cart_id: uuid.UUID) -> list[PaymentStatus]:
    with request_scope():
        payments = injection.get_instance(PaymentTable).find_many(PaymentDb.cart_id == cart_id)
    return [payment.status for payment in payments]


def payment_item_lines(payment_id: uuid.UUID) -> list[tuple[uuid.UUID, int, decimal.Decimal]]:
    with request_scope():
        payment_items = injection.get_instance(PaymentItemTable).find_many(PaymentItemDb.payment_id == payment_id)
    return [(item.product_id, item.quantity, item.unit_price) for item in payment_items]


def connections_in_use() -> int:
    """How many database connections are taken from the pool right now"""
    pool = injection.get_instance(Database).engine.pool
    assert isinstance(pool, sqlalchemy.QueuePool)
    return pool.checkedout()
