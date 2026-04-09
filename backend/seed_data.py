import random
from datetime import datetime, timedelta
from .database import engine, SessionLocal, Base
from .models import User, Product, Interaction

# Create all tables
Base.metadata.create_all(bind=engine)

def seed_data():
    db = SessionLocal()

    # Drop everything to start fresh if you are rerunning this, actually let's just 
    # assume the database file was deleted before running. If not, don't double seed users.
    if db.query(User).first():
        pass # We will still allow proceeding, but let's clear it first if we want perfect seeds
        # For simplicity, we assume we delete the DB file before this runs.

    # 1. Create Users
    users = [
        User(name="Alice", email="alice@example.com"),
        User(name="Bob", email="bob@example.com"),
        User(name="Charlie", email="charlie@example.com"),
        User(name="Diana", email="diana@example.com"),
        User(name="Evan", email="evan@example.com"),
        User(name="Fiona", email="fiona@example.com"),
        User(name="George", email="george@example.com"),
    ]
    db.add_all(users)
    db.commit()

    # 2. Create Products
    products_data = [
        # Laptops
        {"name": "ProBook X15", "category": "Laptops", "price": 1200.0, "rating": 4.5},
        {"name": "GamerRig Z", "category": "Laptops", "price": 1500.0, "rating": 4.8},
        {"name": "UltraThin Air 13", "category": "Laptops", "price": 999.0, "rating": 4.7},
        {"name": "Developer Pro Station", "category": "Laptops", "price": 2100.0, "rating": 4.9},
        
        # Accessories
        {"name": "Wireless Mouse Master", "category": "Accessories", "price": 50.0, "rating": 4.6},
        {"name": "Mechanical Keyboard K1", "category": "Accessories", "price": 100.0, "rating": 4.7},
        {"name": "Laptop Sleeve 15-inch", "category": "Accessories", "price": 30.0, "rating": 4.2},
        {"name": "Ergonomic Desk Chair", "category": "Accessories", "price": 200.0, "rating": 4.5},
        {"name": "Dual Monitor Stand", "category": "Accessories", "price": 65.0, "rating": 4.3},
        {"name": "USB-C Hub Multiport", "category": "Accessories", "price": 45.0, "rating": 4.8},

        # Audio
        {"name": "Noise Cancelling Headphones V2", "category": "Audio", "price": 250.0, "rating": 4.9},
        {"name": "Bluetooth Earbuds Mini", "category": "Audio", "price": 80.0, "rating": 4.1},
        {"name": "Studio Monitor Speakers", "category": "Audio", "price": 300.0, "rating": 4.6},
        {"name": "Gaming Headset 7.1", "category": "Audio", "price": 120.0, "rating": 4.4},

        # Photography
        {"name": "Mirrorless Camera Z Alpha", "category": "Photography", "price": 950.0, "rating": 4.8},
        {"name": "Camera Standard Lens 50mm", "category": "Photography", "price": 200.0, "rating": 4.4},
        {"name": "Camera Tripod Basic", "category": "Photography", "price": 40.0, "rating": 3.9},
        {"name": "Pro Drone with 4K Camera", "category": "Photography", "price": 800.0, "rating": 4.7},

        # Smart Home
        {"name": "Smart Hub Assistant", "category": "Smart Home", "price": 99.0, "rating": 4.3},
        {"name": "Smart LED Bulb Color", "category": "Smart Home", "price": 25.0, "rating": 4.5},
        {"name": "Smart Thermostat Pro", "category": "Smart Home", "price": 150.0, "rating": 4.8},
        {"name": "WiFi Security Camera", "category": "Smart Home", "price": 130.0, "rating": 4.2},

        # Wearables
        {"name": "Fitness Tracker Band", "category": "Wearables", "price": 60.0, "rating": 4.1},
        {"name": "Smartwatch Series X", "category": "Wearables", "price": 350.0, "rating": 4.9},
    ]

    for p in products_data:
        # Default placeholder images based on category
        cat_img_map = {
            "Laptops": "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=600&q=80",
            "Accessories": "https://plus.unsplash.com/premium_photo-1664194583917-b0ba07c4ce2a?w=600&q=80",
            "Audio": "https://images.unsplash.com/photo-1618366712010-f4ae9c647dcb?w=600&q=80",
            "Photography": "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=600&q=80",
            "Smart Home": "https://images.unsplash.com/photo-1558002038-10bca007d4b4?w=600&q=80",
            "Wearables": "https://images.unsplash.com/photo-1579586337278-3befd40fd17a?w=600&q=80"
        }
        prod = Product(**p, image_url=cat_img_map.get(p["category"], "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=600&q=80"))
        db.add(prod)
    db.commit()

    # 3. Simulate Interactions (Purchase and View History)
    all_users = db.query(User).all()
    all_products = db.query(Product).all()

    interactions = []
    def add_interaction(u, p, i_type, days_ago):
        interactions.append(Interaction(
            user_id=u.id, 
            product_id=p.id, 
            interaction_type=i_type, 
            timestamp=datetime.utcnow() - timedelta(days=days_ago)
        ))

    # Helper function to find by name
    p_by_name = {p.name: p for p in all_products}

    # Alice (Laptops & Accessories)
    add_interaction(users[0], p_by_name["ProBook X15"], "view", 10)
    add_interaction(users[0], p_by_name["ProBook X15"], "purchase", 9)
    add_interaction(users[0], p_by_name["UltraThin Air 13"], "view", 8)
    add_interaction(users[0], p_by_name["Wireless Mouse Master"], "view", 8)
    add_interaction(users[0], p_by_name["Laptop Sleeve 15-inch"], "purchase", 8)
    add_interaction(users[0], p_by_name["USB-C Hub Multiport"], "view", 2)

    # Diana (Laptops & Accessories - Similar to Alice)
    add_interaction(users[3], p_by_name["GamerRig Z"], "view", 12)
    add_interaction(users[3], p_by_name["GamerRig Z"], "purchase", 11)
    add_interaction(users[3], p_by_name["Mechanical Keyboard K1"], "purchase", 11)
    add_interaction(users[3], p_by_name["Gaming Headset 7.1"], "view", 5)

    # Bob (Photography)
    add_interaction(users[1], p_by_name["Mirrorless Camera Z Alpha"], "view", 20)
    add_interaction(users[1], p_by_name["Mirrorless Camera Z Alpha"], "purchase", 18)
    add_interaction(users[1], p_by_name["Camera Standard Lens 50mm"], "purchase", 18)
    add_interaction(users[1], p_by_name["Pro Drone with 4K Camera"], "view", 2)

    # Charlie (Audio & Smart Home)
    add_interaction(users[2], p_by_name["Noise Cancelling Headphones V2"], "view", 5)
    add_interaction(users[2], p_by_name["Noise Cancelling Headphones V2"], "purchase", 3)
    add_interaction(users[2], p_by_name["Smart Hub Assistant"], "view", 1)

    # Evan (Wearables focus)
    add_interaction(users[4], p_by_name["Fitness Tracker Band"], "purchase", 30)
    add_interaction(users[4], p_by_name["Smartwatch Series X"], "view", 2)
    
    # Fiona (Mixed - testing cold start items)
    add_interaction(users[5], p_by_name["Smart LED Bulb Color"], "view", 1)
    
    db.add_all(interactions)
    db.commit()

    print("Successfully seeded extensive user, product, and mock interaction history!")
    db.close()

if __name__ == "__main__":
    seed_data()
