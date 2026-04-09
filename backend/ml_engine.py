import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy.orm import Session
from sqlalchemy.orm import Session
from .models import Interaction, Product

def get_personalized_recommendations(user_id: int, db: Session, limit: int = 4):
    """
    Generate personalized recommendations using simple Item-Item collaborative filtering
    based on the user's interaction history.
    """
    # 1. Fetch all interactions
    interactions = db.query(Interaction).all()
    if not interactions:
        return []

    # Prepare DataFrame
    data = [{"user_id": i.user_id, "product_id": i.product_id, "type": i.interaction_type} for i in interactions]
    df = pd.DataFrame(data)

    # Assign weights: purchase = 3, view = 1
    df['weight'] = df['type'].map({'purchase': 3, 'view': 1})
    
    # Aggregate weights per user-product combo to form implicit ratings
    cf_data = df.groupby(["user_id", "product_id"])["weight"].sum().reset_index()

    # Create User-Item Matrix
    user_item_matrix = cf_data.pivot(index="user_id", columns="product_id", values="weight").fillna(0)

    # If the user has no history or is completely new, fallback to popular items
    if user_id not in user_item_matrix.index:
        return get_popular_recommendations(db, limit)

    # Calculate item-item similarity using cosine similarity
    # We transpose to get items as rows, compute similarity, then convert to DataFrame
    item_sim_matrix = cosine_similarity(user_item_matrix.T)
    item_sim_df = pd.DataFrame(item_sim_matrix, index=user_item_matrix.columns, columns=user_item_matrix.columns)

    # Get the products the user has interacted with
    user_history = user_item_matrix.loc[user_id]
    interacted_products = user_history[user_history > 0].index.tolist()

    # Find similar items
    recommendations = {}
    for item_id in interacted_products:
        similar_items = item_sim_df[item_id].sort_values(ascending=False).drop(item_id, errors='ignore')
        for sim_item, score in similar_items.items():
            if sim_item not in interacted_products:
                if sim_item not in recommendations:
                    recommendations[sim_item] = score * user_history[item_id] 
                else:
                    recommendations[sim_item] += score * user_history[item_id]

    # Sort descending
    sorted_recs = sorted(recommendations.items(), key=lambda x: x[1], reverse=True)[:limit]

    final_recs = []
    for pid, _ in sorted_recs:
        prod = db.query(Product).filter(Product.id == pid).first()
        if prod:
            final_recs.append({
                "product": prod,
                "explanation": "Because you viewed similar items"
            })

    # If we don't have enough collaborative filtering results, fill with popular items
    if len(final_recs) < limit:
        needed = limit - len(final_recs)
        popular = get_popular_recommendations(db, needed, exclude_ids=[p['product'].id for p in final_recs] + interacted_products)
        final_recs.extend(popular)

    return final_recs

def get_popular_recommendations(db: Session, limit: int = 4, exclude_ids: list = []):
    """Fallback recommendation: simply recommend the most interacted products."""
    interactions = db.query(Interaction.product_id).all()
    df = pd.DataFrame([{"product_id": i[0]} for i in interactions])
    
    if df.empty:
        # Just return random if no interactions exist at all
        prods = db.query(Product).filter(Product.id.notin_(exclude_ids)).limit(limit).all()
        return [{"product": p, "explanation": "New Arrival"} for p in prods]

    popular_ids = df['product_id'].value_counts().index.tolist()
    
    recs = []
    for pid in popular_ids:
        if pid not in exclude_ids:
            prod = db.query(Product).filter(Product.id == pid).first()
            if prod:
                recs.append({
                    "product": prod,
                    "explanation": "Popular among similar users"
                })
                if len(recs) == limit:
                    break
    
    # If still not enough
    if len(recs) < limit:
        all_exclude = exclude_ids + [r["product"].id for r in recs]
        more = db.query(Product).filter(Product.id.notin_(all_exclude)).limit(limit - len(recs)).all()
        recs.extend([{"product": m, "explanation": "Recommended for you"} for m in more])
        
    return recs

def get_hybrid_recommendations(user_id: int, db: Session, limit: int = 4):
    """
    Combines Collaborative Filtering with Content-Based Filtering (Hybrid).
    Solves the Cold-Start problem using TF-IDF on product metadata.
    """
    # First get the collaborative recommendations
    cf_recs = get_personalized_recommendations(user_id, db, limit=limit)
    
    # If the user is new and we only got Popular items (which happens when CF fails),
    # let's inject some content-based variety if there's any interaction at all
    interactions = db.query(Interaction).filter(Interaction.user_id == user_id).all()
    
    if not interactions:
        return cf_recs # Truly cold start user - just return popular items
        
    # Get user's interacting history
    history_ids = [i.product_id for i in interactions]
    
    # Let's run a TF-IDF content similarity on the last viewed item
    last_item_id = history_ids[-1]
    
    products = db.query(Product).all()
    df = pd.DataFrame([{"id": p.id, "text": f"{p.name} {p.category} {p.category}"} for p in products])
    
    tfidf = TfidfVectorizer(stop_words='english')
    tfidf_matrix = tfidf.fit_transform(df['text'])
    
    content_sim_matrix = cosine_similarity(tfidf_matrix)
    sim_df = pd.DataFrame(content_sim_matrix, index=df['id'], columns=df['id'])
    
    # Find similar items to the last interacted item
    similar = sim_df[last_item_id].sort_values(ascending=False).drop(last_item_id, errors='ignore')
    
    hybrid_recs = []
    cf_ids = [r['product'].id for r in cf_recs]
    
    # Take top 2 content-based recs and merge them into the results
    for pid, score in similar.items():
        if pid not in history_ids and pid not in cf_ids:
            prod = db.query(Product).filter(Product.id == pid).first()
            if prod and score > 0.1:
                hybrid_recs.append({
                    "product": prod,
                    "explanation": "Because you recently viewed this category"
                })
            if len(hybrid_recs) >= 2:
                break
                
    # Merge them (prioritizing CF, but mixing in CB)
    final = (cf_recs[:limit - len(hybrid_recs)] + hybrid_recs)
    return final

def search_products_tfidf(query: str, db: Session, limit: int = 10):
    """
    A smart fuzzy search that uses NLP (TF-IDF) to find products conceptually related to the query.
    """
    products = db.query(Product).all()
    if not products:
        return []

    # Build corpus
    corpus = [f"{p.name} {p.category}" for p in products]
    
    # Add the query to the corpus
    corpus.append(query)
    
    tfidf = TfidfVectorizer(stop_words='english')
    try:
        tfidf_matrix = tfidf.fit_transform(corpus)
        # Compare last item (query) against everything else
        similarities = cosine_similarity(tfidf_matrix[-1:], tfidf_matrix[:-1]).flatten()
        
        # Zip product IDs with scores
        scores = [(products[i].id, sim) for i, sim in enumerate(similarities) if sim > 0.05]
        scores.sort(key=lambda x: x[1], reverse=True)
        
        results = []
        for pid, _ in scores[:limit]:
            prod = next(p for p in products if p.id == pid)
            results.append(prod)
            
        return results
    except ValueError:
        # Happens if query is completely empty or just stop words
        return []

def get_cross_selling_recommendations(product_category: str, db: Session, limit: int = 3):
    """Rule-based cross-selling based on category."""
    rules = {
        "Laptops": ["Accessories", "Audio"],
        "Accessories": ["Laptops"],
        "Photography": ["Accessories"],
        "Audio": ["Accessories"]
    }
    target_cats = rules.get(product_category, [])
    
    if not target_cats:
        return []

    prods = db.query(Product).filter(Product.category.in_(target_cats)).limit(limit).all()
    return [{"product": p, "explanation": "Frequently bought together"} for p in prods]
