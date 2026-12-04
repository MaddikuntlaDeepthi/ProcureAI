
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database.models import SupplierPerformance


class PerformanceRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, performance_id: str):

        return self.db.get(
            SupplierPerformance,
            performance_id
        )

    def get_by_supplier(
        self,
        supplier_id: str,
        limit: int = 12,
    ):

        if not 1 <= limit <= 100:
            raise ValueError("Invalid limit")

        statement = (
            select(SupplierPerformance)
            .where(
                SupplierPerformance.supplier_id == supplier_id
            )
            .order_by(SupplierPerformance.month.desc())
            .limit(limit)
        )

        return self.db.scalars(statement).all()

    def get_latest(self, supplier_id: str):

        records = self.get_by_supplier(
            supplier_id,
            limit=1
        )

        return records[0] if records else None

    def get_summary(self, supplier_id: str):

        statement = select(
            func.count().label("months"),
            func.sum(
                SupplierPerformance.total_orders
            ).label("total_orders"),
            func.sum(
                SupplierPerformance.on_time_deliveries
            ).label("on_time_deliveries"),
            func.sum(
                SupplierPerformance.units_received
            ).label("units_received"),
            func.sum(
                SupplierPerformance.defective_units
            ).label("defective_units"),
            func.avg(
                SupplierPerformance.compliance_score
            ).label("avg_compliance"),
            func.avg(
                SupplierPerformance.performance_score
            ).label("avg_performance"),
        ).where(
            SupplierPerformance.supplier_id == supplier_id
        )

        result = self.db.execute(statement).mappings().one()

        if result["months"] == 0:
            return None

        def rounded(value):

            return Decimal(str(value)).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

        delivery_rate = (
            Decimal(result["on_time_deliveries"])
            / Decimal(result["total_orders"])
            * 100
        )

        quality_rate = (
            Decimal(
                result["units_received"]
                - result["defective_units"]
            )
            / Decimal(result["units_received"])
            * 100
        )

        return {
            "supplier_id": supplier_id,
            "months_analyzed": result["months"],
            "total_orders": result["total_orders"],
            "on_time_deliveries": result["on_time_deliveries"],
            "units_received": result["units_received"],
            "defective_units": result["defective_units"],
            "on_time_delivery_rate": str(
                rounded(delivery_rate)
            ),
            "quality_acceptance_rate": str(
                rounded(quality_rate)
            ),
            "average_compliance_score": str(
                rounded(result["avg_compliance"])
            ),
            "average_performance_score": str(
                rounded(result["avg_performance"])
            ),
        }

    def count(self):

        return self.db.scalar(
            select(func.count())
            .select_from(SupplierPerformance)
        )

    @staticmethod
    def to_dict(record):

        if record is None:
            return None

        return {
            "performance_id": record.performance_id,
            "supplier_id": record.supplier_id,
            "month": record.month,
            "total_orders": record.total_orders,
            "on_time_deliveries": record.on_time_deliveries,
            "late_deliveries": record.late_deliveries,
            "units_received": record.units_received,
            "defective_units": record.defective_units,
            "on_time_delivery_rate": str(
                record.on_time_delivery_rate
            ),
            "quality_acceptance_rate": str(
                record.quality_acceptance_rate
            ),
            "compliance_score": record.compliance_score,
            "performance_score": str(
                record.performance_score
            ),
            "risk_level": record.risk_level,
        }
