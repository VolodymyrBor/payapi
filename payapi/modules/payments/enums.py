import enum


class PaymentStatus(enum.StrEnum):
    PENDING = 'pending'  # Created, the provider hasn't answered yet
    SUCCEEDED = 'succeeded'  # The provider charged the card
    FAILED = 'failed'  # The provider declined the charge
