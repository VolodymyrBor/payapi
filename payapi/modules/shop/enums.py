import enum


class CartStatus(enum.StrEnum):
    ACTIVE = 'active'  # The user can still add or remove products
    CHECKED_OUT = 'checked_out'  # The user paid for the cart
    ABANDONED = 'abandoned'  # The user did not pay and started a new cart
