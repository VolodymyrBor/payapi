from payapi.core import errors

from .db_models import Base


class TableError(errors.AppError):
    """Error of an operation on a `Table`"""

    def __init__(self, model_cls: type[Base], message: str):
        super().__init__(f'{model_cls.__name__}: {message}')
        self.model_cls = model_cls


class RowNotFoundError(TableError, errors.NotFoundError):
    def __init__(self, model_cls: type[Base]):
        super().__init__(model_cls, 'not found')


class UniqueViolationError(TableError, errors.ConflictError):
    def __init__(self, model_cls: type[Base], constraint_name: str | None):
        super().__init__(model_cls, f'violates the unique constraint {constraint_name}')
        self.constraint_name = constraint_name  # Tells which rule was broken, e.g. `uq_payments_cart_id_live`
