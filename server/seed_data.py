import json
import random
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

random.seed(42)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_PATH = DATA_DIR / "products.json"
TOTAL_PRODUCTS = 500
MODEL_NAME = "all-MiniLM-L6-v2"

CATEGORY_BLUEPRINTS = {
    "Tops": {
        "subcategories": ["T-Shirts", "Shirts", "Kurtas"],
        "items": [
            "Cotton Round Neck T-Shirt",
            "Oxford Formal Shirt",
            "Linen Straight Kurta",
            "Pique Polo T-Shirt",
            "Checked Flannel Shirt",
            "Solid Henley Tee",
        ],
    },
    "Bottoms": {
        "subcategories": ["Trousers", "Jeans", "Shorts"],
        "items": [
            "Slim Fit Chino Trousers",
            "Straight Fit Denim Jeans",
            "Utility Cargo Shorts",
            "Tapered Jersey Joggers",
            "Wide-Leg Palazzo Pants",
            "Distressed Denim Shorts",
        ],
    },
    "Footwear": {
        "subcategories": ["Sneakers", "Formal Shoes", "Sandals"],
        "items": [
            "Cushioned Running Sneakers",
            "Leather Derby Shoes",
            "Everyday Slider Sandals",
            "Canvas Slip-On Shoes",
            "Chunky Trail Shoes",
            "Handcrafted Kolhapuri Sandals",
        ],
    },
    "Accessories": {
        "subcategories": ["Watches", "Belts", "Sunglasses"],
        "items": [
            "Analog Wrist Watch",
            "Reversible Leather Belt",
            "Aviator Sunglasses",
            "Digital Sports Watch",
            "Braided Canvas Belt",
            "Wayfarer Sunglasses",
        ],
    },
    "Outerwear": {
        "subcategories": ["Jackets", "Blazers", "Raincoats"],
        "items": [
            "Quilted Puffer Jacket",
            "Wool Blend Blazer",
            "Packable Lightweight Raincoat",
            "Denim Trucker Jacket",
            "Ribbed Bomber Jacket",
            "Belted Trench Coat",
        ],
    },
    "Dresses": {
        "subcategories": ["Midi Dresses", "Maxi Dresses", "A-Line Dresses"],
        "items": [
            "Floral Print Midi Dress",
            "Embroidered Maxi Dress",
            "Button-Front A-Line Dress",
            "Ruched Wrap Dress",
            "Collared Shirt Dress",
            "Sequin Party Dress",
        ],
    },
    "Bags": {
        "subcategories": ["Backpacks", "Handbags", "Sling Bags"],
        "items": [
            "Padded Laptop Backpack",
            "Structured Tote Handbag",
            "Crossbody Sling Bag",
            "Weatherproof Hiking Backpack",
            "Snap-Close Clutch Handbag",
            "Canvas Messenger Bag",
        ],
    },
    "Sportswear": {
        "subcategories": ["Activewear Tees", "Track Pants", "Sports Shoes"],
        "items": [
            "Dry-Fit Training Tee",
            "Zip-Pocket Track Pants",
            "High-Grip Basketball Shoes",
            "Compression Running Leggings",
            "Quick-Dry Yoga Shorts",
            "Breathable Cricket Jersey",
        ],
    },
    "Home": {
        "subcategories": ["Bedding", "Decor", "Kitchenware"],
        "items": [
            "Percale Cotton Bedsheet Set",
            "Glazed Ceramic Table Vase",
            "Triply Stainless Cookware Set",
            "Cooling Memory Foam Pillow",
            "Framed Wall Art Print",
            "Scandinavian Desk Lamp",
        ],
    },
    "Electronics": {
        "subcategories": ["Headphones", "Smartwatches", "Speakers"],
        "items": [
            "Wireless Over-Ear Headphones",
            "Fitness Tracking Smartwatch",
            "Portable Bluetooth Speaker",
            "Noise-Cancelling Earbuds",
            "Hot-Swap Mechanical Keyboard",
            "65W Fast Charging Power Bank",
        ],
    },
}

BRANDS = [
    "Aurelio",
    "Urbanite",
    "Zenova Co",
    "Northloom",
    "Kavi House",
    "Marigold & Co",
    "Trailhead",
    "Basil Leaf",
    "Rivet Club",
    "Solstice",
    "Indigo Dune",
    "Copperline",
    "Wildfern",
    "Metro Muse",
    "Everly",
    "Terra Nine",
    "Loomcraft",
    "Peakform",
    "Velvet Ash",
    "Orbit Daily",
]

FIT_PREFIXES = [
    "Men's Slim Fit",
    "Women's Relaxed Fit",
    "Unisex Classic",
    "Men's Regular Fit",
    "Women's Tailored",
    "Unisex Everyday",
]

APPAREL_CATEGORIES = {"Tops", "Bottoms", "Footwear", "Outerwear", "Dresses", "Sportswear"}

MATERIAL_TAGS = [
    "cotton",
    "linen",
    "denim",
    "leather",
    "wool blend",
    "bamboo fabric",
    "vegan leather",
    "handloom",
    "water resistant",
    "breathable mesh",
]

VIBE_TAGS = [
    "casual",
    "party wear",
    "office wear",
    "festive",
    "streetwear",
    "travel essentials",
    "eco friendly",
    "bestseller",
    "new arrival",
    "trending now",
]


def build_catalog():
    seen_titles = set()
    products = []
    while len(products) < TOTAL_PRODUCTS:
        number = len(products) + 1
        product_id = f"prod_{number:03d}"
        category = random.choice(list(CATEGORY_BLUEPRINTS.keys()))
        blueprint = CATEGORY_BLUEPRINTS[category]
        subcategory = random.choice(blueprint["subcategories"])
        base_item = random.choice(blueprint["items"])
        brand = random.choice(BRANDS)
        style = random.choice(FIT_PREFIXES) if category in APPAREL_CATEGORIES else ""
        title_parts = [brand, style, base_item]
        title = " ".join(part for part in title_parts if part)
        if title in seen_titles:
            continue
        seen_titles.add(title)
        tag_pool = {category.lower(), subcategory.lower()}
        tag_pool.update(random.sample(MATERIAL_TAGS, random.randint(1, 2)))
        tag_pool.update(random.sample(VIBE_TAGS, random.randint(1, 2)))
        tags = random.sample(sorted(tag_pool), min(len(tag_pool), random.randint(3, 5)))
        products.append(
            {
                "product_id": product_id,
                "title": title,
                "category": category,
                "subcategory": subcategory,
                "price": round(random.uniform(199, 9999), 2),
                "image_url": f"https://picsum.photos/seed/{product_id}/300/400",
                "tags": tags,
                "purchase_count": random.randint(10, 5000),
                "view_count": random.randint(100, 50000),
            }
        )
    return products


def main():
    print(f"Generating {TOTAL_PRODUCTS} synthetic products...")
    products = build_catalog()
    texts = [
        f"{p['title']}. {p['category']} > {p['subcategory']}. Tags: {', '.join(p['tags'])}"
        for p in products
    ]
    print(f"Loading {MODEL_NAME} and encoding embeddings...")
    model = SentenceTransformer(MODEL_NAME)
    embeddings = model.encode(
        texts, batch_size=64, show_progress_bar=False, convert_to_numpy=True
    )
    for product, embedding in zip(products, embeddings):
        product["embedding"] = [round(float(x), 6) for x in embedding]
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
        json.dump(products, handle, ensure_ascii=False)
    categories = sorted({p["category"] for p in products})
    distribution = {c: sum(1 for p in products if p["category"] == c) for c in categories}
    print(f"Category distribution: {distribution}")
    print(f"Wrote {len(products)} products to {OUTPUT_PATH}")
    print(f"Seeded {len(products)} products")


if __name__ == "__main__":
    main()
