
import re

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.database.repositories.product_repository import (
    ProductRepository
)


PRODUCT_ALIASES = {
    "business laptop": [
        "business laptops",
        "laptop",
        "laptops",
        "notebook",
        "notebooks"
    ],
    "desktop computer": [
        "desktop computers",
        "desktop",
        "desktops",
        "desktop pc",
        "desktop pcs"
    ],
    "monitor": [
        "monitors",
        "computer monitor",
        "computer monitors"
    ],
    "keyboard": ["keyboards"],
    "mouse": ["mice", "computer mouse"],
    "network router": [
        "network routers",
        "router",
        "routers"
    ],
    "network switch": [
        "network switches"
    ],
    "printer": ["printers"],
    "external ssd": [
        "external ssds",
        "external solid state drive",
        "external solid state drives"
    ],
    "ups": [
        "ups units",
        "uninterruptible power supply"
    ],
    "office chair": [
        "office chairs"
    ],
    "office desk": [
        "office desks"
    ],
    "projector": ["projectors"],
    "webcam": ["webcams"],
    "headset": ["headsets"],
    "industrial sensor": [
        "industrial sensors"
    ],
    "cctv camera": [
        "cctv cameras",
        "security camera",
        "security cameras"
    ],
    "access control system": [
        "access control systems"
    ],
    "air conditioner": [
        "air conditioners",
        "ac units"
    ],
    "server": ["servers"]
}


def normalize_product_name(value: str) -> str:

    value = value.casefold().strip()

    value = re.sub(
        r"[-_]+",
        " ",
        value
    )

    value = re.sub(
        r"\s+",
        " ",
        value
    )

    return value


@dataclass
class ProductResolutionResult:

    status: str
    original_query: str
    normalized_query: str
    match_method: str | None
    product: dict | None
    candidates: list[dict]
    message: str

    def to_dict(self) -> dict:

        return {
            "status": self.status,
            "original_query": self.original_query,
            "normalized_query": self.normalized_query,
            "match_method": self.match_method,
            "product": self.product,
            "candidates": self.candidates,
            "message": self.message
        }


class ProductResolutionService:

    def __init__(self, db: Session):

        self.repository = ProductRepository(db)

    def resolve(
        self,
        product_name: str
    ) -> ProductResolutionResult:

        if not isinstance(product_name, str):

            raise TypeError(
                "Product name must be a string"
            )

        query = normalize_product_name(
            product_name
        )

        if not query:

            raise ValueError(
                "Product name cannot be empty"
            )

        products = self.repository.get_all(
            limit=100
        )

        if self.repository.count() > len(products):

            raise RuntimeError(
                "Catalog exceeds current resolver capacity"
            )

        exact_matches = []
        alias_matches = []

        for product in products:

            catalog_name = normalize_product_name(
                product.product_name
            )

            if query == catalog_name:

                exact_matches.append(product)

            aliases = PRODUCT_ALIASES.get(
                catalog_name,
                []
            )

            normalized_aliases = {
                normalize_product_name(alias)
                for alias in aliases
            }

            if query in normalized_aliases:

                alias_matches.append(product)

        # Exact catalog matches take priority

        matches = exact_matches or alias_matches

        match_method = (
            "EXACT"
            if exact_matches
            else "ALIAS"
        )

        if len(matches) == 1:

            product = self.repository.to_dict(
                matches[0]
            )

            return ProductResolutionResult(
                status="RESOLVED",
                original_query=product_name,
                normalized_query=query,
                match_method=match_method,
                product=product,
                candidates=[],
                message=(
                    "Product successfully matched "
                    "to the procurement catalog."
                )
            )

        if len(matches) > 1:

            return ProductResolutionResult(
                status="AMBIGUOUS",
                original_query=product_name,
                normalized_query=query,
                match_method=match_method,
                product=None,
                candidates=[
                    self.repository.to_dict(product)
                    for product in matches
                ],
                message=(
                    "Multiple products matched. "
                    "User confirmation is required."
                )
            )

        # Partial matches are suggestions only

        candidates = []

        for product in products:

            catalog_name = normalize_product_name(
                product.product_name
            )

            if query in catalog_name:

                candidates.append(
                    self.repository.to_dict(product)
                )

        if candidates:

            return ProductResolutionResult(
                status="CLARIFICATION_REQUIRED",
                original_query=product_name,
                normalized_query=query,
                match_method="PARTIAL",
                product=None,
                candidates=candidates,
                message=(
                    "Possible catalog matches found. "
                    "Please confirm the required product."
                )
            )

        return ProductResolutionResult(
            status="NOT_FOUND",
            original_query=product_name,
            normalized_query=query,
            match_method=None,
            product=None,
            candidates=[],
            message=(
                "The requested product was not found "
                "in the procurement catalog."
            )
        )
