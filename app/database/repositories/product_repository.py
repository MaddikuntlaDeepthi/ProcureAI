
from decimal import Decimal

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database.models import Product


class ProductRepository:

    def __init__(self, db: Session):

        self.db = db

    def get_by_id(self, product_id: str):

        return self.db.get(Product, product_id)

    def get_all(self, limit: int = 100):

        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")

        statement = (
            select(Product)
            .order_by(Product.product_id)
            .limit(limit)
        )

        return self.db.scalars(statement).all()

    def search(
        self,
        name: str | None = None,
        category: str | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        min_stock: int | None = None,
        limit: int = 100,
    ):

        if not 1 <= limit <= 100:
            raise ValueError("Invalid limit")

        for price in (min_price, max_price):

            if price is not None:
                if not price.is_finite() or price < 0:
                    raise ValueError("Invalid price")

        if min_price is not None and max_price is not None:

            if min_price > max_price:
                raise ValueError("Invalid price range")

        statement = select(Product)

        if name:

            statement = statement.where(
                Product.product_name.icontains(
                    name, autoescape=True
                )
            )

        if category:

            statement = statement.where(
                func.lower(Product.category)
                == category.strip().lower()
            )

        if min_price is not None:

            statement = statement.where(
                Product.reference_price >= min_price
            )

        if max_price is not None:

            statement = statement.where(
                Product.reference_price <= max_price
            )

        if min_stock is not None:

            if min_stock < 0:
                raise ValueError("Invalid stock quantity")

            statement = statement.where(
                Product.stock_quantity >= min_stock
            )

        statement = statement.order_by(
            Product.reference_price,
            Product.product_id
        ).limit(limit)

        return self.db.scalars(statement).all()

    def get_categories(self):

        statement = (
            select(Product.category)
            .distinct()
            .order_by(Product.category)
        )

        return self.db.scalars(statement).all()

    def count(self):

        statement = (
            select(func.count())
            .select_from(Product)
        )

        return self.db.scalar(statement)

    @staticmethod
    def to_dict(product):

        if product is None:
            return None

        return {
            "product_id": product.product_id,
            "product_name": product.product_name,
            "category": product.category,
            "reference_price": str(product.reference_price),
            "currency": product.currency,
            "stock_quantity": product.stock_quantity,
        }
