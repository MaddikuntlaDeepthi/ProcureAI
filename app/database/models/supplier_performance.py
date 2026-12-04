
from decimal import Decimal

from sqlalchemy import (
    String,
    Integer,
    Numeric,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class SupplierPerformance(Base):

    __tablename__ = "supplier_performance"

    performance_id: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )

    supplier_id: Mapped[str] = mapped_column(
        ForeignKey("suppliers.supplier_id"),
        index=True
    )

    month: Mapped[str] = mapped_column(
        String(7), index=True
    )

    total_orders: Mapped[int] = mapped_column(Integer)

    on_time_deliveries: Mapped[int] = mapped_column(Integer)

    late_deliveries: Mapped[int] = mapped_column(Integer)

    units_received: Mapped[int] = mapped_column(Integer)

    defective_units: Mapped[int] = mapped_column(Integer)

    on_time_delivery_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 2)
    )

    quality_acceptance_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 2)
    )

    compliance_score: Mapped[int] = mapped_column(Integer)

    performance_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2)
    )

    risk_level: Mapped[str] = mapped_column(String(20))

    supplier = relationship(
        "Supplier", back_populates="performance_records"
    )

    __table_args__ = (
        UniqueConstraint(
            "supplier_id", "month",
            name="uq_supplier_performance_month"
        ),
        CheckConstraint(
            "month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'",
            name="ck_performance_month"
        ),
        CheckConstraint(
            "total_orders > 0",
            name="ck_performance_total_orders"
        ),
        CheckConstraint(
            "on_time_deliveries >= 0 AND late_deliveries >= 0",
            name="ck_performance_delivery_counts"
        ),
        CheckConstraint(
            "on_time_deliveries + late_deliveries = total_orders",
            name="ck_performance_order_consistency"
        ),
        CheckConstraint(
            "units_received > 0",
            name="ck_performance_units"
        ),
        CheckConstraint(
            "defective_units BETWEEN 0 AND units_received",
            name="ck_performance_defects"
        ),
        CheckConstraint(
            "on_time_delivery_rate BETWEEN 0 AND 100",
            name="ck_performance_delivery_rate"
        ),
        CheckConstraint(
            "quality_acceptance_rate BETWEEN 0 AND 100",
            name="ck_performance_quality_rate"
        ),
        CheckConstraint(
            "compliance_score BETWEEN 0 AND 100",
            name="ck_performance_compliance"
        ),
        CheckConstraint(
            "performance_score BETWEEN 0 AND 100",
            name="ck_performance_score"
        ),
        CheckConstraint(
            "risk_level IN ('Low', 'Medium', 'High')",
            name="ck_performance_risk"
        ),
    )
