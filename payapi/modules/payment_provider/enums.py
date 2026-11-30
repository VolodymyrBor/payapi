import enum


class ChargeStatus(enum.StrEnum):
    SUCCEEDED = 'succeeded'  # The card was charged
    DECLINED = 'declined'  # The provider refused to charge the card, e.g. for insufficient funds
