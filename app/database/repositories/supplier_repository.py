
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database.models import Supplier


class SupplierRepository:

    def __init__(self, db: Session):

        self.db = db

    def get_by_id(self, supplier_id: str):

        """Retrieve a supplier using its primary key."""

        return self.db.get(Supplier, supplier_id)

    def get_all(self, limit: int = 100):

        """Retrieve all suppliers up to a limit."""

        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")

        statement = (
            select(Supplier)
            .order_by(Supplier.supplier_id)
            .limit(limit)
        )

        return self.db.scalars(statement).all()

    def search(
        self,
        name: str | None = None,
        city: str | None = None,
        verified: bool | None = None,
        risk_level: str | None = None,
        min_quality_score: int | None = None,
        min_delivery_score: int | None = None,
        limit: int = 100,
    ):

        """Search suppliers using dynamic filters."""

        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")

        statement = select(Supplier)

        if name:
            statement = statement.where(
                Supplier.supplier_name.icontains(
                    name, autoescape=True
                )
            )

        if city:
            statement = statement.where(
                func.lower(Supplier.city) == city.lower()
            )

        if verified is not None:
            statement = statement.where(
                Supplier.verified == verified
            )

        if risk_level is not None:

            risk_level = risk_level.strip().title()

            if risk_level not in ("Low", "Medium", "High"):
                raise ValueError("Invalid risk level")

            statement = statement.where(
                Supplier.risk_level == risk_level
            )

        if min_quality_score is not None:

            if not 0 <= min_quality_score <= 100:
                raise ValueError("Invalid quality score")

            statement = statement.where(
                Supplier.quality_score >= min_quality_score
            )

        if min_delivery_score is not None:

            if not 0 <= min_delivery_score <= 100:
                raise ValueError("Invalid delivery score")

            statement = statement.where(
                Supplier.delivery_score >= min_delivery_score
            )

        statement = statement.order_by(
            Supplier.quality_score.desc(),
            Supplier.delivery_score.desc(),
            Supplier.supplier_id
        ).limit(limit)

        return self.db.scalars(statement).all()

    def get_eligible_suppliers(self, limit: int = 100):

        """Retrieve verified suppliers without high risk."""

        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")

        statement = (
            select(Supplier)
            .where(
                Supplier.verified.is_(True),
                Supplier.risk_level.in_(["Low", "Medium"])
            )
            .order_by(
                Supplier.quality_score.desc(),
                Supplier.delivery_score.desc(),
                Supplier.supplier_id
            )
            .limit(limit)
        )

        return self.db.scalars(statement).all()

    def count(self):

        """Return total supplier count."""

        statement = select(func.count()).select_from(Supplier)

        return self.db.scalar(statement)

    @staticmethod
    def to_dict(supplier):

        """Convert an ORM object into a dictionary."""

        if supplier is None:
            return None

        return {
            "supplier_id": supplier.supplier_id,
            "supplier_name": supplier.supplier_name,
            "city": supplier.city,
            "email": supplier.email,
            "quality_score": supplier.quality_score,
            "delivery_score": supplier.delivery_score,
            "risk_level": supplier.risk_level,
            "verified": supplier.verified,
            "payment_terms_days": supplier.payment_terms_days,
        }
