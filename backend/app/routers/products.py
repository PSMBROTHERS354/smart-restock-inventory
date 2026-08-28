from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.product import Product
from app.schemas.anomaly import AllAnomaliesResponse, AnomalyDayRead, AnomalyList, ProductAnomalySummary
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate
from app.schemas.reorder import ReorderMetricsRead, ReorderRecommendationList
from app.services.anomaly import AnomalyDay, detect_usage_anomalies, explain_anomaly
from app.services.demand import ReorderMetrics, get_reorder_metrics

router = APIRouter(prefix="/products", tags=["products"])

# Only the most statistically significant anomalies (by |z-score|) get a real
# Groq call when listing across every product at once; a real dataset can
# easily have dozens flagged, and a blocking call per anomaly doesn't scale
# to a single page load. The rest still get a real (templated) explanation,
# just not an LLM-generated one. The calls that do go to Groq run in
# parallel since they're pure network I/O.
MAX_LLM_ANOMALY_EXPLANATIONS = 20
ANOMALY_EXPLANATION_WORKERS = 8


def _to_read(metrics: ReorderMetrics) -> ReorderMetricsRead:
    data = metrics.__dict__.copy()
    data["anomalies"] = [AnomalyDayRead.model_validate(a.__dict__) for a in metrics.anomalies]
    return ReorderMetricsRead.model_validate(data)


@router.get("", response_model=List[ProductRead])
def list_products(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    category: Optional[str] = None,
    db: Session = Depends(get_db),
) -> List[Product]:
    query = db.query(Product)
    if category:
        query = query.filter(Product.category == category)
    return query.order_by(Product.name).offset(skip).limit(limit).all()


@router.get("/reorder-recommendations", response_model=ReorderRecommendationList)
def list_reorder_recommendations(
    only_needed: bool = Query(True, description="Return only products that need reordering"),
    db: Session = Depends(get_db),
) -> ReorderRecommendationList:
    products = db.query(Product).order_by(Product.name).all()
    metrics = [get_reorder_metrics(db, p) for p in products]
    if only_needed:
        metrics = [m for m in metrics if m.needs_reorder]
    metrics.sort(key=lambda m: (m.days_until_stockout is None, m.days_until_stockout or 9999))
    items = [_to_read(m) for m in metrics]
    return ReorderRecommendationList(items=items, count=len(items))


def _explanation_key(product: Product, anomaly: AnomalyDay) -> Tuple[int, str, str]:
    return (product.id, anomaly.day.isoformat(), anomaly.anomaly_type)


@router.get("/anomalies/all", response_model=AllAnomaliesResponse)
def list_all_anomalies(db: Session = Depends(get_db)) -> AllAnomaliesResponse:
    products = db.query(Product).order_by(Product.name).all()

    per_product_anomalies: Dict[int, List[AnomalyDay]] = {}
    pairs: List[Tuple[Product, AnomalyDay]] = []
    for product in products:
        anomalies = detect_usage_anomalies(db, product)
        if not anomalies:
            continue
        per_product_anomalies[product.id] = anomalies
        pairs.extend((product, a) for a in anomalies)

    pairs.sort(key=lambda pair: abs(pair[1].z_score or 0), reverse=True)
    llm_pairs = pairs[:MAX_LLM_ANOMALY_EXPLANATIONS]
    fallback_pairs = pairs[MAX_LLM_ANOMALY_EXPLANATIONS:]

    explanations: Dict[Tuple[int, str, str], str] = {}
    if llm_pairs:
        with ThreadPoolExecutor(max_workers=ANOMALY_EXPLANATION_WORKERS) as executor:
            future_to_pair = {
                executor.submit(explain_anomaly, product, anomaly, True): (product, anomaly)
                for product, anomaly in llm_pairs
            }
            for future in as_completed(future_to_pair):
                product, anomaly = future_to_pair[future]
                explanations[_explanation_key(product, anomaly)] = future.result()

    for product, anomaly in fallback_pairs:
        explanations[_explanation_key(product, anomaly)] = explain_anomaly(product, anomaly, use_llm=False)

    items: List[ProductAnomalySummary] = []
    for product in products:
        anomalies = per_product_anomalies.get(product.id)
        if not anomalies:
            continue
        entries = [
            AnomalyDayRead.model_validate(
                {**a.__dict__, "explanation": explanations[_explanation_key(product, a)]}
            )
            for a in anomalies
        ]
        items.append(
            ProductAnomalySummary(
                product_id=product.id,
                sku=product.sku,
                name=product.name,
                category=product.category,
                anomalies=entries,
                count=len(entries),
            )
        )

    return AllAnomaliesResponse(items=items, count=len(items))


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: int, db: Session = Depends(get_db)) -> Product:
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)) -> Product:
    existing = db.query(Product).filter(Product.sku == payload.sku).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="SKU already exists")

    product = Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
) -> Product:
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value)

    db.commit()
    db.refresh(product)
    return product


@router.get("/{product_id}/reorder", response_model=ReorderMetricsRead)
def get_product_reorder_metrics(product_id: int, db: Session = Depends(get_db)) -> ReorderMetricsRead:
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return _to_read(get_reorder_metrics(db, product))


@router.get("/{product_id}/anomalies", response_model=AnomalyList)
def get_product_anomalies(product_id: int, db: Session = Depends(get_db)) -> AnomalyList:
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    anomalies = detect_usage_anomalies(db, product)
    return AnomalyList(
        product_id=product.id,
        sku=product.sku,
        lookback_days=settings.demand_lookback_days,
        anomalies=[AnomalyDayRead.model_validate(a.__dict__) for a in anomalies],
        count=len(anomalies),
    )
