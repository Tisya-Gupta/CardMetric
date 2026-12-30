"""Plain facts every installation needs. Merchants carry no offers or reward claims."""

from datetime import date
from decimal import Decimal

# key, label, group on the insights page, transaction type
CATEGORIES = [
    ("SMARTPHONES", "Smartphones", "ONLINE_SHOPPING", "PURCHASE"),
    ("ELECTRONICS", "Electronics & appliances", "ONLINE_SHOPPING", "PURCHASE"),
    ("FASHION", "Fashion", "ONLINE_SHOPPING", "PURCHASE"),
    ("BEAUTY", "Beauty & personal care", "ONLINE_SHOPPING", "PURCHASE"),
    ("HOME", "Home & furniture", "ONLINE_SHOPPING", "PURCHASE"),
    ("GROCERIES", "Groceries", "OFFLINE_SHOPPING", "PURCHASE"),
    ("JEWELLERY", "Jewellery", "OFFLINE_SHOPPING", "PURCHASE"),
    ("HEALTH", "Health & pharmacy", "OFFLINE_SHOPPING", "PURCHASE"),
    ("DINING", "Dining", "DINING", "PURCHASE"),
    ("FOOD_DELIVERY", "Food delivery", "DINING", "PURCHASE"),
    ("FLIGHTS", "Flights", "TRAVEL", "PURCHASE"),
    ("HOTELS", "Hotels", "TRAVEL", "PURCHASE"),
    ("TRAINS_BUSES", "Trains & buses", "TRAVEL", "PURCHASE"),
    ("CABS", "Cabs", "TRAVEL", "PURCHASE"),
    ("ENTERTAINMENT", "Movies & entertainment", "ENTERTAINMENT", "PURCHASE"),
    ("EDUCATION", "Education", "OTHER", "PURCHASE"),
    ("INSURANCE", "Insurance", "OTHER", "PURCHASE"),
    ("UTILITIES", "Utilities & recharge", "OTHER", "PURCHASE"),
    ("FUEL", "Fuel", "OTHER", "FUEL"),
    ("RENT", "Rent", "OTHER", "RENT"),
    ("WALLET_LOAD", "Wallet load", "OTHER", "WALLET_LOAD"),
    ("GIFT_CARDS", "Gift cards", "OTHER", "GIFT_CARD"),
    ("OTHER", "Something else", "OTHER", "PURCHASE"),
]

GST = ("GST_FINANCIAL_SERVICES", Decimal(18), date(2017, 7, 1))

# name, slug, channel, domain, usual category, other names
MERCHANTS = [
    ("Amazon", "amazon", "ONLINE", "amazon.in", "ELECTRONICS", ["amazon india"]),
    ("Flipkart", "flipkart", "ONLINE", "flipkart.com", "ELECTRONICS", []),
    ("Myntra", "myntra", "ONLINE", "myntra.com", "FASHION", []),
    ("Ajio", "ajio", "ONLINE", "ajio.com", "FASHION", []),
    ("Nykaa", "nykaa", "BOTH", "nykaa.com", "BEAUTY", []),
    ("Croma", "croma", "BOTH", "croma.com", "ELECTRONICS", []),
    ("Reliance Digital", "reliance-digital", "BOTH", "reliancedigital.in", "ELECTRONICS", []),
    ("Tata CLiQ", "tata-cliq", "ONLINE", "tatacliq.com", "FASHION", []),
    ("BigBasket", "bigbasket", "ONLINE", "bigbasket.com", "GROCERIES", ["big basket"]),
    ("Swiggy", "swiggy", "ONLINE", "swiggy.com", "FOOD_DELIVERY", []),
    ("Zomato", "zomato", "ONLINE", "zomato.com", "FOOD_DELIVERY", []),
    ("MakeMyTrip", "makemytrip", "ONLINE", "makemytrip.com", "FLIGHTS", ["mmt"]),
    ("Cleartrip", "cleartrip", "ONLINE", "cleartrip.com", "FLIGHTS", []),
    ("IRCTC", "irctc", "ONLINE", "irctc.co.in", "TRAINS_BUSES", []),
    ("Uber", "uber", "ONLINE", "uber.com", "CABS", []),
    ("BookMyShow", "bookmyshow", "ONLINE", "bookmyshow.com", "ENTERTAINMENT", []),
]
