from fastapi import FastAPI, Depends, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel

from .database import engine, Base, get_db
from .models import User, Product, Interaction
from .ml_engine import get_hybrid_recommendations, get_cross_selling_recommendations, search_products_tfidf

app = FastAPI(title="AI Recommendation API")

# Setup CORS perfectly for local Vite development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Models for Request Bodies
class InteractionCreate(BaseModel):
    user_id: int
    product_id: int
    interaction_type: str # 'view' or 'purchase'

# ------------- Endpoints ------------- #

@app.get("/users")
def get_users(db: Session = Depends(get_db)):
    users = db.query(User).all()
    return users

@app.get("/products")
def get_products(db: Session = Depends(get_db)):
    products = db.query(Product).all()
    return products

@app.get("/product/{product_id}")
def get_product_details(product_id: int, user_id: Optional[int] = None, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Basic DYNAMIC PRICING Logic
    current_price = product.price
    discount_applied = False
    
    if user_id:
        view_count = db.query(Interaction).filter(
            Interaction.user_id == user_id,
            Interaction.product_id == product_id,
            Interaction.interaction_type == "view"
        ).count()
        
        # If user viewed the product strictly > 3 times, give them a 10% discount
        if view_count > 3:
            current_price = round(product.price * 0.90, 2)
            discount_applied = True

    # Cross-Selling Recommendations
    cross_sell = get_cross_selling_recommendations(product.category, db)

    return {
        "product": product,
        "dynamic_price": current_price if discount_applied else None,
        "discount_applied": discount_applied,
        "cross_sell": cross_sell
    }

@app.get("/recommendations/{user_id}")
def get_recommendations(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    # Use the new hybrid engine instead of just CF
    recs = get_hybrid_recommendations(user_id, db)
    return {"recommendations": recs}

@app.get("/search")
def search_products(q: str = "", db: Session = Depends(get_db)):
    if not q.strip():
        # Fallback to all products if empty
        return db.query(Product).all()
        
    results = search_products_tfidf(q, db)
    return results

@app.get("/analytics")
def get_admin_analytics(db: Session = Depends(get_db)):
    # 1. Total Interactions & Conversion
    total_views = db.query(Interaction).filter(Interaction.interaction_type == "view").count()
    total_purchases = db.query(Interaction).filter(Interaction.interaction_type == "purchase").count()
    conversion_rate = round((total_purchases / total_views * 100), 2) if total_views > 0 else 0

    # 2. Total Users & Products
    total_users = db.query(User).count()
    total_products = db.query(Product).count()

    # 3. Top Trending Product (Most Interactions recently)
    interactions = db.query(Interaction.product_id).all()
    if interactions:
        import pandas as pd
        df = pd.DataFrame([{"pid": i[0]} for i in interactions])
        top_product_id = df['pid'].value_counts().index[0]
        top_product = db.query(Product).filter(Product.id == int(top_product_id)).first()
        top_product_name = top_product.name if top_product else "N/A"
    else:
        top_product_name = "N/A"

    return {
        "metrics": [
            {"label": "Total Views", "value": f"{total_views}", "icon": "ri-eye-line"},
            {"label": "Total Purchases", "value": f"{total_purchases}", "icon": "ri-shopping-bag-3-line"},
            {"label": "Conversion Rate", "value": f"{conversion_rate}%", "icon": "ri-percent-line"},
            {"label": "Total Users", "value": f"{total_users}", "icon": "ri-user-smile-line"}
        ],
        "topProduct": top_product_name,
        "totalProducts": total_products
    }

@app.post("/interaction")
def record_interaction(interaction: InteractionCreate, db: Session = Depends(get_db)):
    new_interaction = Interaction(
        user_id=interaction.user_id,
        product_id=interaction.product_id,
        interaction_type=interaction.interaction_type,
        timestamp=datetime.utcnow()
    )
    db.add(new_interaction)
    db.commit()
    return {"status": "success", "message": "Interaction recorded"}

