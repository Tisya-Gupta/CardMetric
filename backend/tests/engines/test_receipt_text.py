from datetime import date
from decimal import Decimal

import pytest

from app.document_processing.ocr import join_rows
from app.document_processing.receipt_text import (
    HIDDEN,
    find_amount,
    find_date,
    find_product,
    find_shop,
    hide_card_numbers,
)
from app.document_processing.shopping_link import belongs_to, read_link

TODAY = date(2026, 12, 30)
KNOWN = {"ShopKart": "shopkart", "Uber": "uber", "big basket": "bigbasket", "BigBasket": "bigbasket"}


@pytest.mark.parametrize(
    ("lines", "amount"),
    [
        (["Sub Total 900.00", "GST 162.00", "Grand Total ₹1,062.00"], "1062.00"),
        (["Total Items 4", "Total: Rs. 1,45,000", "You saved 500"], "145000"),
        (["TOTAL", "₹ 349.50"], "349.50"),
        (["Total 1200", "Round off 0.20", "Net Payable 1200.20", "Cash 1500"], "1200.20"),
        (["Invoice total INR 80,000.00 on 12/12/2026"], "80000.00"),
        (["GrandTotal3 3,200.00"], "3200.00"),
        (["Sub Total3,400.00", "Grand Total3,200.00"], "3200.00"),
        (["Total349.50"], "349.50"),
        (["GrandTotal3", "3,200.00"], "3200.00"),
        (["Total Rs3,200 only"], "3200"),
        (["SubTotal 90.00", "Total:Rs.100.50/-"], "100.50"),
        (["Total 14:33"], None),
        (["Total 12/12/2026"], None),
        (["Milk 60", "Bread 45", "Laptop 99999"], None),
        (["Total 0.00"], None),
        (["Total tax 18%", "Total 10%"], None),
        ([], None),
    ],
)
def test_amount_is_only_taken_from_a_total(lines, amount):
    assert find_amount(lines) == (Decimal(amount) if amount else None)


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("Date: 05/12/2026", date(2026, 12, 5)),
        ("05-12-26 14:33", date(2026, 12, 5)),
        ("2026-12-05", date(2026, 12, 5)),
        ("5th December, 2026", date(2026, 12, 5)),
        ("05 Dec 26", date(2026, 12, 5)),
        ("Dec 5, 2026", date(2026, 12, 5)),
        ("31/12/2026", None),
        ("05/12/2020", None),
        ("45/13/2026", None),
        ("Table 12 token 45", None),
    ],
)
def test_dates_are_indian_and_plausible(text, day):
    assert find_date([text], TODAY) == day


def test_a_line_that_says_date_wins():
    assert find_date(["Member since 01/06/2026", "Dated 20/12/2026"], TODAY) == date(2026, 12, 20)


def test_shop():
    assert find_shop(["TAX INVOICE", "SHOPKART RETAIL PVT LTD"], KNOWN) == (None, "shopkart")
    assert find_shop(["Tuberose Flowers", "12 MG Road"], KNOWN) == ("Tuberose Flowers", None)
    assert find_shop(["Tax Invoice", "GSTIN 27AAA", "*** Sharma Stores ***"], KNOWN) == (
        "Sharma Stores",
        None,
    )
    assert find_shop(["12345", "Receipt"], KNOWN) == (None, None)


def test_product():
    assert find_product(["Item  Qty  Price", "1 Basmati Rice 5kg 2 1,200.00", "Total"]) == "Basmati Rice 5kg"
    assert find_product(["Item", "Blue Shirt3,200.00"]) == "Blue Shirt"
    assert find_product(["Milk 60"]) is None


def test_card_numbers_are_hidden():
    assert hide_card_numbers("VISA XXXX XXXX XXXX 1234 approved") == f"VISA {HIDDEN} approved"
    assert hide_card_numbers("Card 4111 1111 1111 1111") == f"Card {HIDDEN}"
    assert hide_card_numbers("Order 98765 total 4,500.00") == "Order 98765 total 4,500.00"


def test_pieces_at_one_height_become_one_line():
    boxes = [
        (100, 120, 300, "1,062.00"),
        (10, 30, 5, "Sharma Stores"),
        (102, 121, 5, "Total"),
        (125, 145, 5, "Thanks"),
    ]
    assert join_rows(boxes) == ["Sharma Stores", "Total 1,062.00", "Thanks"]


@pytest.mark.parametrize(
    ("url", "host", "product"),
    [
        ("https://www.amazon.in/Samsung-Galaxy-M35-5G/dp/B0D812DY6P/ref=sr_1_1?x=1", "amazon.in", "Samsung Galaxy M35 5G"),
        ("flipkart.com/boat-rockerz-450/p/itm5e1?pid=ACC", "flipkart.com", "Boat Rockerz 450"),
        ("https://www.myntra.com/shirts/roadster/roadster-men-blue-shirt/1234567/buy", "myntra.com", "Roadster Men Blue Shirt"),
        ("https://shop.example.in/", "shop.example.in", None),
        ("https://amzn.in/d/abc12", "amzn.in", None),
        ("HTTPS://WWW.CROMA.COM/a%20red%20kettle.html", "croma.com", "A Red Kettle"),
    ],
)  # fmt: skip
def test_links_are_read_as_text(url, host, product):
    link = read_link(url)
    assert link and (link.host, link.product) == (host, product)


@pytest.mark.parametrize(
    "url",
    ["javascript:alert(1)", "file:///etc/passwd", "https://user:pw@amazon.in/x", "just words", "http://localhost/x",
     "http://127.0.0.1/", "https://amazon.in:8443/x", "http://[::1", "https://"],
)  # fmt: skip
def test_other_text_is_no_link(url):
    assert read_link(url) is None


def test_domains_are_compared_whole():
    assert belongs_to("m.amazon.in", "amazon.in") and belongs_to("amazon.in", "amazon.in")
    assert not belongs_to("notamazon.in", "amazon.in") and not belongs_to("amazon.in.evil.com", "amazon.in")
