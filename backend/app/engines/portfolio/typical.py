"""How a purchase of each category usually looks, for spending that was declared rather than recorded.

The codes are the standard merchant category codes (ISO 18245). They only say what kind of shop is meant.
"""

from typing import Literal

Channel = Literal["ONLINE", "OFFLINE"]

TYPICAL: dict[str, tuple[str, Channel]] = {
    "SMARTPHONES": ("5732", "ONLINE"),
    "ELECTRONICS": ("5732", "ONLINE"),
    "FASHION": ("5651", "ONLINE"),
    "BEAUTY": ("5977", "ONLINE"),
    "HOME": ("5712", "ONLINE"),
    "GROCERIES": ("5411", "OFFLINE"),
    "JEWELLERY": ("5944", "OFFLINE"),
    "HEALTH": ("5912", "OFFLINE"),
    "DINING": ("5812", "OFFLINE"),
    "FOOD_DELIVERY": ("5814", "ONLINE"),
    "FLIGHTS": ("4511", "ONLINE"),
    "HOTELS": ("7011", "ONLINE"),
    "TRAINS_BUSES": ("4112", "ONLINE"),
    "CABS": ("4121", "ONLINE"),
    "ENTERTAINMENT": ("7832", "ONLINE"),
    "EDUCATION": ("8299", "ONLINE"),
    "INSURANCE": ("6300", "ONLINE"),
    "UTILITIES": ("4900", "ONLINE"),
    "FUEL": ("5541", "OFFLINE"),
    "RENT": ("6513", "ONLINE"),
    "WALLET_LOAD": ("6540", "ONLINE"),
    "GIFT_CARDS": ("5947", "ONLINE"),
    "OTHER": ("5399", "OFFLINE"),
}
