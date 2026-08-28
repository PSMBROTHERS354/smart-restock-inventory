from __future__ import annotations

import argparse
import random
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Set, Tuple

from faker import Faker
from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.models.alert import Alert
from app.models.product import Product
from app.models.restock import PendingRestock
from app.models.supplier import Supplier
from app.models.transaction import Transaction, TransactionType
from app.services.simulation import (
    SALE_PROBABILITY,
    expected_daily_sale_volume,
    sample_adjustment_qty,
    sample_sale_qty,
)

fake = Faker()

CATEGORIES = [
    "Electronics",
    "Groceries",
    "Office Supplies",
    "Clothing",
    "Home & Garden",
    "Health & Beauty",
    "Sports",
    "Automotive",
]

# Per-category (template, options) pairs: template has at most one "{}" slot,
# filled from options to produce a plausible product-type + descriptor/size/
# variant combination (e.g. "Wireless Bluetooth Earbuds", "USB-C Fast Charger
# 65W"). Descriptors are kept specific to their template rather than shared
# across a whole category, so combinations stay semantically sensible instead
# of pairing e.g. "65W" with a yoga mat.
PRODUCT_NAME_TEMPLATES: Dict[str, List[Tuple[str, List[str]]]] = {
    "Electronics": [
        ("{} Bluetooth Earbuds", ["Wireless", "True Wireless", "Noise Cancelling", "Sport", "Waterproof"]),
        ("USB-C Fast Charger {}W", ["20", "30", "45", "65", "100"]),
        ("Mechanical Keyboard {}", ["RGB", "Compact", "Wireless", "TKL", "Hot-Swappable"]),
        ("{} Wireless Mouse", ["Ergonomic", "Compact", "Gaming", "Silent"]),
        ("{} Bluetooth Speaker", ["Portable", "Waterproof", "Mini", "Outdoor"]),
        ("{}mAh Power Bank", ["5000", "10000", "20000", "26800"]),
        ("HDMI Cable {}ft", ["3", "6", "10", "15", "25"]),
        ("Smart Plug {}", ["Single", "2-Pack", "4-Pack"]),
        ("{} Noise Cancelling Headphones", ["Over-Ear", "Wireless", "Studio"]),
        ("Laptop Stand {}", ["Adjustable", "Aluminum", "Foldable", "Ergonomic"]),
        ("Wireless Charging Pad {}W", ["7.5", "10", "15"]),
        ("{} Webcam", ["1080p", "4K", "HD"]),
        ("{} Phone Case", ["Clear", "Rugged", "Slim", "MagSafe"]),
        ("Portable SSD {}", ["500GB", "1TB", "2TB"]),
        ("{} USB-C Hub", ["7-in-1", "4-Port", "Multiport"]),
    ],
    "Groceries": [
        ("Organic Rolled Oats {}oz", ["16", "32", "42"]),
        ("Extra Virgin Olive Oil {}", ["500ml", "1L", "2L"]),
        ("Sparkling Water {}-Pack", ["8", "12", "24"]),
        ("{} Almond Butter", ["Creamy", "Crunchy", "Organic", "Unsalted"]),
        ("Whole Wheat Pasta {}oz", ["12", "16", "24"]),
        ("{} Greek Yogurt", ["Plain", "Vanilla", "Nonfat", "Organic"]),
        ("Ground Coffee {}oz", ["12", "20", "32"]),
        ("{} Honey", ["Raw", "Organic", "Wildflower", "Clover"]),
        ("Brown Rice {}lb", ["2", "5", "10"]),
        ("{} Trail Mix", ["Deluxe", "Tropical", "Nut & Berry", "Protein"]),
        ("Herbal Tea {}-Count", ["20", "40"]),
        ("{} Peanut Butter", ["Creamy", "Crunchy", "Natural", "Organic"]),
        ("Canned Black Beans {}oz", ["15", "28"]),
        ("{} Granola Bars 6-Pack", ["Oats & Honey", "Chocolate Chip", "Berry"]),
        ("Sea Salt {}oz", ["16", "26"]),
    ],
    "Health & Beauty": [
        ("Vitamin C Serum {}ml", ["15", "30", "50"]),
        ("{} Electric Toothbrush", ["Rechargeable", "Sonic", "Travel"]),
        ("SPF {} Sunscreen Lotion", ["30", "50", "70"]),
        ("{} Shampoo", ["Moisturizing", "Volumizing", "Anti-Dandruff", "Color-Safe"]),
        ("Hyaluronic Acid Moisturizer {}oz", ["1.7", "2", "4"]),
        ("{} Lip Balm", ["SPF 15", "Tinted", "Unscented", "Vanilla"]),
        ("{} Facial Cleansing Brush", ["Rechargeable", "Silicone", "Waterproof"]),
        ("Nail Polish Set {}-Piece", ["6", "12"]),
        ("{} Body Lotion", ["Shea Butter", "Coconut", "Fragrance-Free"]),
        ("Hair Dryer {}W", ["1800", "2000"]),
        ("{} Face Mask 5-Pack", ["Charcoal", "Hydrating", "Clay"]),
        ("{} Electric Razor", ["Cordless", "Rechargeable", "Precision"]),
        ("Makeup Brush Set {}-Piece", ["8", "12", "16"]),
        ("{} Deodorant", ["Aluminum-Free", "Sport", "Sensitive Skin"]),
        ("Perfume {}ml", ["30", "50", "100"]),
    ],
    "Home & Garden": [
        ("Ceramic Plant Pot {}in", ["6", "8", "10", "12"]),
        ("LED String Lights {}ft", ["10", "20", "50"]),
        ("{} Watering Can", ["Stainless Steel", "Plastic", "Copper"]),
        ("{} Throw Blanket", ["Fleece", "Knit", "Sherpa"]),
        ("Scented Candle {}oz", ["8", "12", "16"]),
        ("{} Garden Gloves", ["Leather", "Rubber-Coated", "Breathable"]),
        ("{} Area Rug", ["5x7", "8x10", "Round"]),
        ("Wall Clock {}in", ["10", "12", "16"]),
        ("{} Throw Pillow Cover", ["Linen", "Velvet", "Cotton"]),
        ("Garden Hose {}ft", ["25", "50", "75"]),
        ("{} Storage Bins 3-Pack", ["Woven", "Plastic", "Collapsible"]),
        ("{} Bird Feeder", ["Hanging", "Squirrel-Proof", "Window"]),
        ("{} Doormat", ["Coir", "Rubber", "Recycled"]),
        ("Solar Garden Lights {}-Pack", ["4", "6", "8"]),
        ("{} Planter Box", ["Raised", "Cedar", "Self-Watering"]),
    ],
    "Sports": [
        ("Yoga Mat {}mm", ["4", "6", "8"]),
        ("{} Dumbbell Set", ["Adjustable", "Rubber-Coated", "Hex"]),
        ("Running Shoes Size {}", ["8", "9", "10", "11"]),
        ("{} Resistance Bands Set", ["5-Piece", "Loop", "Tube"]),
        ("Water Bottle {}oz", ["24", "32", "40"]),
        ("{} Foam Roller", ["High-Density", "Textured", "Travel"]),
        ("{} Jump Rope", ["Speed", "Weighted", "Adjustable"]),
        ("{} Gym Bag", ["Duffel", "Backpack", "Waterproof"]),
        ("Basketball Size {}", ["6", "7"]),
        ("{} Yoga Blocks 2-Pack", ["Foam", "Cork"]),
        ("{} Bike Helmet", ["Road", "Mountain", "Kids"]),
        ("Kettlebell {}lb", ["15", "25", "35"]),
        ("{} Tennis Racket", ["Beginner", "Pro", "Lightweight"]),
        ("Camping Tent {}-Person", ["2", "4", "6"]),
        ("{} Hiking Backpack", ["30L", "40L", "Waterproof"]),
    ],
    "Automotive": [
        ("Synthetic Motor Oil {}", ["5W-30", "10W-40", "0W-20"]),
        ("{} Windshield Wiper Blades", ["22-inch", "24-inch", "Winter"]),
        ("{} Car Phone Mount", ["Magnetic", "Vent", "Dashboard"]),
        ("Car Battery {}", ["12V", "Group 35", "AGM"]),
        ("{} Floor Mats 4-Piece", ["All-Weather", "Rubber", "Carpet"]),
        ("{} Tire Pressure Gauge", ["Digital", "Analog"]),
        ("{} Car Vacuum", ["Portable", "Cordless", "Wet/Dry"]),
        ("Jump Starter {}mAh", ["12000", "20000"]),
        ("{} Seat Covers", ["Leather", "Neoprene", "Universal"]),
        ("Car Wax {}oz", ["12", "16"]),
        ("{} Air Freshener", ["Vent Clip", "Gel", "New Car Scent"]),
        ("{} Brake Pads", ["Ceramic", "Front", "Rear"]),
        ("{} Dash Cam", ["1080p", "4K", "Dual"]),
        ("{} Cabin Air Filter", ["Standard", "Activated Carbon"]),
        ("{} Roof Rack", ["Universal", "Crossbar"]),
    ],
    "Clothing": [
        ("{} Cotton Crew Neck T-Shirt", ["Classic", "Slim Fit", "Organic"]),
        ("{} Fleece Zip Hoodie", ["Full-Zip", "Half-Zip", "Sherpa-Lined"]),
        ("Running Socks {}-Pack", ["3", "6"]),
        ("{} Denim Jacket", ["Classic", "Distressed", "Cropped"]),
        ("{} Yoga Leggings", ["High-Waist", "Seamless", "Pocket"]),
        ("{} Wool Beanie", ["Cuffed", "Slouchy", "Ribbed"]),
        ("{} Flannel Shirt", ["Plaid", "Buffalo Check"]),
        ("{} Rain Jacket", ["Waterproof", "Packable", "Lightweight"]),
        ("Boxer Briefs {}-Pack", ["3", "5"]),
        ("{} Baseball Cap", ["Adjustable", "Snapback", "Mesh"]),
        ("{} Swim Trunks", ["Quick-Dry", "Board Short", "Solid"]),
        ("{} Cardigan Sweater", ["Chunky Knit", "V-Neck", "Open Front"]),
        ("Compression Sleeves {}-Pack", ["1", "2"]),
        ("{} Sun Hat", ["Wide Brim", "Packable", "UPF 50"]),
        ("Thermal Base Layer {}", ["Top", "Bottom"]),
    ],
    "Office Supplies": [
        ("Gel Pens {}-Pack", ["8", "12", "24"]),
        ("Sticky Notes {}in", ["3x3", "4x4", "1.5x2"]),
        ("{} Wireless Mouse", ["Ergonomic", "Compact", "Silent"]),
        ("{} Stapler", ["Heavy-Duty", "Mini", "Desktop"]),
        ("Printer Paper {}-Ream", ["1", "5", "10"]),
        ("{} Highlighters 6-Pack", ["Pastel", "Classic", "Chisel Tip"]),
        ("File Folders {}-Pack", ["25", "50", "100"]),
        ("{} Desk Organizer", ["Mesh", "Bamboo", "Stackable"]),
        ("Binder Clips {}-Pack", ["12", "24"]),
        ("{} Whiteboard", ["Magnetic", "24x36in", "Portable"]),
        ("Notebook {}-Pack", ["1", "3", "5"]),
        ("{} Label Maker", ["Wireless", "Handheld"]),
        ("Paper Clips {}-Box", ["100", "500"]),
        ("{} Desk Lamp", ["LED", "Adjustable", "USB-Powered"]),
        ("Correction Tape {}-Pack", ["2", "4"]),
    ],
}


def _generate_product_name(category: str, used: Set[str]) -> str:
    templates = PRODUCT_NAME_TEMPLATES.get(category) or PRODUCT_NAME_TEMPLATES["Electronics"]
    name = ""
    for _ in range(10):
        template, options = random.choice(templates)
        value = random.choice(options) if options else ""
        name = template.format(value)
        if name not in used:
            break
    used.add(name)
    return name


SUPPLIER_NAMES = [
    "Northwind Wholesale",
    "Global Parts Co.",
    "FreshMart Distribution",
    "Summit Supply Chain",
    "BlueLine Logistics",
    "PrimeSource Industries",
    "Atlas Trading Group",
    "Evergreen Merchants",
    "Metro Bulk Suppliers",
    "Pacific Goods Ltd.",
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def clear_data(db: Session) -> None:
    db.query(Alert).delete()
    db.query(PendingRestock).delete()
    db.query(Transaction).delete()
    db.query(Product).delete()
    db.query(Supplier).delete()
    db.commit()


def _velocity_tier() -> str:
    roll = random.random()
    if roll < 0.2:
        return "fast"
    if roll < 0.65:
        return "medium"
    return "slow"


def _daily_sale_units(tier: str) -> float:
    if tier == "fast":
        return random.uniform(8, 25)
    if tier == "medium":
        return random.uniform(2, 8)
    return random.uniform(0.3, 2)


def _events_today(day: datetime) -> int:
    """Number of discrete transaction events for one product on one day.

    Matches the live ticker's per-product daily cadence (5-15+ events/day) so
    seeded history and live-generated days come from the same distribution
    instead of the live ticker's activity looking anomalous purely because
    history only ever had one lump transaction per day. Weekends run a bit
    quieter, which also gives anomaly detection real day-to-day variance to
    work with beyond pure randomness.
    """
    base = random.randint(5, 15)
    if day.weekday() >= 5:
        base = max(1, int(round(base * random.uniform(0.5, 0.85))))
    return base


def seed_database(db: Session, product_count: int | None = None, history_days: int | None = None) -> dict:
    num_products = product_count or random.randint(50, 100)
    num_days = history_days or random.randint(30, 60)

    suppliers: list[Supplier] = []
    for name in SUPPLIER_NAMES:
        supplier = Supplier(
            name=name,
            contact_email=fake.company_email(),
            average_lead_time_days=round(random.uniform(2, 10), 1),
        )
        db.add(supplier)
        suppliers.append(supplier)
    db.flush()

    products: list[Product] = []
    product_velocities: dict[int, float] = {}
    daily_rates: list[float] = []
    used_names_by_category: Dict[str, Set[str]] = defaultdict(set)

    for i in range(num_products):
        tier = _velocity_tier()
        daily_rate = _daily_sale_units(tier)
        daily_rates.append(daily_rate)
        supplier = random.choice(suppliers)
        lead_time = round(random.uniform(2, supplier.average_lead_time_days + 3), 1)
        safety = random.randint(3, 15)
        threshold = max(safety + 5, int(daily_rate * lead_time * 0.8))
        category = random.choice(CATEGORIES)

        product = Product(
            sku=f"SKU-{1000 + i:04d}",
            name=_generate_product_name(category, used_names_by_category[category]),
            category=category,
            unit_cost=round(random.uniform(1.5, 250.0), 2),
            supplier_id=supplier.id,
            lead_time_days=lead_time,
            current_stock=0,
            reorder_threshold=threshold,
            safety_stock=safety,
            target_coverage_days=random.choice([7, 10, 14, 21]),
        )
        db.add(product)
        products.append(product)

    db.flush()
    for product, daily_rate in zip(products, daily_rates):
        product_velocities[product.id] = daily_rate

    start_date = _utcnow() - timedelta(days=num_days)
    transaction_count = 0
    running_stock: Dict[int, int] = {p.id: random.randint(40, 200) for p in products}
    # In-memory restock scheduler mirroring the live ticker's PendingRestock
    # queue: a product can only have one order in flight at a time, and it
    # arrives lead_time_days after being placed rather than instantly.
    restock_arrival_day: Dict[int, Optional[int]] = {p.id: None for p in products}
    restock_qty: Dict[int, int] = {p.id: 0 for p in products}

    for day_offset in range(num_days):
        day = start_date + timedelta(days=day_offset)
        for product in products:
            # Fulfill a due restock order before the day's sales activity.
            arrival = restock_arrival_day[product.id]
            if arrival is not None and day_offset >= arrival:
                receipt_qty = restock_qty[product.id]
                running_stock[product.id] += receipt_qty
                db.add(
                    Transaction(
                        product_id=product.id,
                        transaction_type=TransactionType.RECEIPT,
                        quantity=receipt_qty,
                        unit_price=product.unit_cost * random.uniform(0.85, 1.0),
                        notes="Historical restock order fulfilled",
                        created_at=day + timedelta(hours=random.randint(6, 10)),
                    )
                )
                transaction_count += 1
                restock_arrival_day[product.id] = None

            for _ in range(_events_today(day)):
                hour = random.randint(7, 21)
                minute = random.randint(0, 59)
                if random.random() < SALE_PROBABILITY:
                    units = sample_sale_qty(product)
                    running_stock[product.id] = max(0, running_stock[product.id] - units)
                    db.add(
                        Transaction(
                            product_id=product.id,
                            transaction_type=TransactionType.SALE,
                            quantity=-units,
                            unit_price=product.unit_cost,
                            notes="Historical sale",
                            created_at=day + timedelta(hours=hour, minutes=minute),
                        )
                    )
                else:
                    units = sample_adjustment_qty()
                    running_stock[product.id] = max(0, running_stock[product.id] + units)
                    db.add(
                        Transaction(
                            product_id=product.id,
                            transaction_type=TransactionType.ADJUSTMENT,
                            quantity=units,
                            notes="Historical inventory adjustment",
                            created_at=day + timedelta(hours=hour, minutes=minute),
                        )
                    )
                transaction_count += 1

            # Demand-responsive restocking: place an order once stock trends
            # low, arriving after its lead time instead of restocking
            # randomly or not at all.
            #
            # Sized and triggered off expected_daily_sale_volume(product) -
            # an estimate of the product's *real* depletion under the shared
            # per-event sampler - rather than the coarse velocity tier
            # assigned at product creation. That tier only shapes
            # reorder_threshold indirectly and can be off from what
            # sample_sale_qty actually generates by several times over,
            # which left most products' restocks both triggered too late
            # (relative to the static reorder_threshold, which doesn't
            # account for lead-time consumption) and sized too small,
            # leaving them stocking out again almost immediately after each
            # restock landed. The live ticker still triggers off
            # reorder_threshold per spec (see
            # app/services/simulation.py::queue_restock_if_needed) - only
            # the historical generator needed the earlier/larger trigger to
            # look like "a business that reorders roughly when it should"
            # end-to-end.
            effective_rate = expected_daily_sale_volume(product)
            dynamic_reorder_point = effective_rate * product.lead_time_days + product.safety_stock
            if (
                running_stock[product.id] <= dynamic_reorder_point
                and restock_arrival_day[product.id] is None
            ):
                target_stock = effective_rate * product.target_coverage_days
                qty = max(int(round(target_stock - running_stock[product.id])), 1)
                restock_qty[product.id] = qty
                restock_arrival_day[product.id] = day_offset + max(1, round(product.lead_time_days))

    for product in products:
        product.current_stock = running_stock[product.id]

    db.commit()
    return {
        "suppliers": len(suppliers),
        "products": num_products,
        "transactions": transaction_count,
        "history_days": num_days,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Smart Restock inventory database")
    parser.add_argument("--fresh", action="store_true", help="Clear existing data before seeding")
    parser.add_argument("--products", type=int, default=None, help="Number of products (default 50-100)")
    parser.add_argument("--days", type=int, default=None, help="Days of history (default 30-60)")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        if args.fresh:
            clear_data(db)
            print("Cleared existing data.")
        stats = seed_database(db, product_count=args.products, history_days=args.days)
        print(
            f"Seeded {stats['suppliers']} suppliers, {stats['products']} products, "
            f"{stats['transactions']} transactions over {stats['history_days']} days."
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
