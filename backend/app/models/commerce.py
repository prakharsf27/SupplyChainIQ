from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Customer(Base):
    __tablename__ = "customers"

    customer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_unique_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    zip_code_prefix: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(CHAR(2), nullable=False, index=True)


class Product(Base):
    __tablename__ = "products"

    product_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    category_name_pt: Mapped[str] = mapped_column(String(120), nullable=False, default="unknown")
    category_name_en: Mapped[str] = mapped_column(
        String(120), nullable=False, default="unknown", index=True
    )
    name_length: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description_length: Mapped[int | None] = mapped_column(Integer, nullable=True)
    photos_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    weight_g: Mapped[int | None] = mapped_column(Integer, nullable=True)
    length_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)

    __table_args__ = (
        CheckConstraint("weight_g IS NULL OR weight_g >= 0", name="ck_products_weight_nonneg"),
        CheckConstraint("length_cm IS NULL OR length_cm >= 0", name="ck_products_length_nonneg"),
        CheckConstraint("height_cm IS NULL OR height_cm >= 0", name="ck_products_height_nonneg"),
        CheckConstraint("width_cm IS NULL OR width_cm >= 0", name="ck_products_width_nonneg"),
    )


class Seller(Base):
    __tablename__ = "sellers"

    seller_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    zip_code_prefix: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(CHAR(2), nullable=False, index=True)


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("customers.customer_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    order_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    purchase_ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_carrier_ts: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivered_customer_ts: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    estimated_delivery_ts: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), primary_key=True
    )
    order_item_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.product_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    seller_id: Mapped[str] = mapped_column(
        ForeignKey("sellers.seller_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    shipping_limit_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    freight_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_order_items_price_nonneg"),
        CheckConstraint("freight_value >= 0", name="ck_order_items_freight_nonneg"),
        CheckConstraint("order_item_id >= 1", name="ck_order_items_item_id_pos"),
    )


class OrderPayment(Base):
    __tablename__ = "order_payments"

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), primary_key=True
    )
    payment_sequential: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    payment_installments: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    __table_args__ = (
        CheckConstraint("payment_value >= 0", name="ck_order_payments_value_nonneg"),
        CheckConstraint("payment_installments >= 0", name="ck_order_payments_installments_nonneg"),
    )


class OrderReview(Base):
    __tablename__ = "order_reviews"

    review_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), primary_key=True, index=True
    )
    review_score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    review_comment_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    review_comment_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_creation_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    review_answer_ts: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint("review_score BETWEEN 1 AND 5", name="ck_order_reviews_score_range"),
        Index("ix_order_reviews_score", "review_score"),
    )
