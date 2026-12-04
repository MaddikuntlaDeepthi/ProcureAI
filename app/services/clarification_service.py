
from app.schemas.procurement_request import (
    ProcurementRequest
)


CLARIFICATION_QUESTIONS = {
    "product_name": (
        "Which product would you like to purchase?"
    ),
    "quantity": (
        "How many units do you require?"
    ),
    "budget": (
        "What is your maximum procurement budget?"
    ),
    "currency": (
        "What is the currency of your budget? "
        "The current system supports INR."
    ),
    "delivery_days": (
        "Within how many days do you need delivery?"
    ),
    "delivery_location": (
        "Where should the products be delivered?"
    )
}


class ClarificationService:

    @staticmethod
    def generate_questions(
        request: ProcurementRequest
    ) -> list[dict]:

        missing = request.get_missing_fields()

        questions = []

        for field in missing:

            # Combine budget and currency questions
            if (
                field == "budget"
                and "currency" in missing
            ):

                questions.append({
                    "fields": ["budget", "currency"],
                    "question": (
                        "What is your maximum budget "
                        "and its currency?"
                    )
                })

                continue

            if (
                field == "currency"
                and "budget" in missing
            ):

                continue

            questions.append({
                "fields": [field],
                "question": (
                    CLARIFICATION_QUESTIONS[field]
                )
            })

        return questions

    @classmethod
    def analyze(
        cls,
        request: ProcurementRequest
    ) -> dict:

        missing = request.get_missing_fields()

        questions = cls.generate_questions(request)

        return {
            "status": (
                "READY_FOR_EVALUATION"
                if not missing
                else "CLARIFICATION_REQUIRED"
            ),
            "missing_fields": missing,
            "questions": questions,
            "question_count": len(questions),
            "can_proceed": not missing
        }

    @staticmethod
    def merge_requests(
        existing: ProcurementRequest,
        follow_up: ProcurementRequest
    ) -> ProcurementRequest:

        merged = existing.model_dump()

        updates = follow_up.model_dump()

        for field, value in updates.items():

            if field == "additional_requirements":

                merged[field] = list(
                    dict.fromkeys(
                        merged[field] + value
                    )
                )

            elif value is not None:

                if (
                    merged[field] is not None
                    and merged[field] != value
                ):

                    raise ValueError(
                        f"Conflicting value for {field}. "
                        "User confirmation required."
                    )

                merged[field] = value

        return ProcurementRequest.model_validate(
            merged
        )
