
import time

from app.rag.hybrid_search import HybridSearch


TEST_CASES = [
    {
        "query": "Who approves procurement above five lakh rupees?",
        "category": "policies",
        "expected": "purchase_approval_policy.pdf"
    },
    {
        "query": "What are the supplier eligibility requirements?",
        "category": "policies",
        "expected": "supplier_eligibility_policy.pdf"
    },
    {
        "query": "What happens when goods receipt is missing?",
        "category": "policies",
        "expected": "invoice_validation_policy.pdf"
    },
    {
        "query": "Explain policy POL002",
        "category": "policies",
        "expected": "purchase_approval_policy.pdf"
    },
    {
        "query": "Explain policy POL003",
        "category": "policies",
        "expected": "invoice_validation_policy.pdf"
    },
    {
        "query": "Can an AI agent execute payments?",
        "category": "policies",
        "expected": "invoice_validation_policy.pdf"
    },
    {
        "query": "Find invoice INV0001",
        "category": "invoices",
        "expected_identifier": "INV0001"
    },
    {
        "query": "Find purchase order PO0018",
        "category": "purchase_orders",
        "expected_identifier": "PO0018"
    },
    {
        "query": "Retrieve quotation QT0004",
        "category": "quotations",
        "expected_identifier": "QT0004"
    },
    {
        "query": "Find goods receipt GRN0003",
        "category": "goods_receipts",
        "expected_identifier": "GRN0003"
    }
]


def is_relevant(result, case):

    if "expected" in case:

        return (
            result["metadata"]["filename"]
            == case["expected"]
        )

    return (
        case["expected_identifier"]
        in result["matched_identifiers"]
    )


def main():

    print("=" * 65)
    print("PROCUREAI HYBRID RETRIEVAL VERIFICATION")
    print("=" * 65)

    top1_hits = 0
    top3_hits = 0
    reciprocal_ranks = []
    latencies = []

    with HybridSearch() as search:

        for index, case in enumerate(
            TEST_CASES,
            start=1
        ):

            start = time.perf_counter()

            results = search.search(
                query=case["query"],
                category=case["category"],
                limit=3
            )

            latency = time.perf_counter() - start

            latencies.append(latency)

            assert all(
                result["metadata"]["category"]
                == case["category"]
                for result in results
            ), "Category filtering failed"

            relevant_rank = None

            print(f"\nCASE {index}")

            print("Query:", case["query"])

            print("Category:", case["category"])

            for rank, result in enumerate(
                results,
                start=1
            ):

                metadata = result["metadata"]

                print(
                    f'{rank}. {metadata["filename"]}'
                    f' | RRF: {result["rrf_score"]:.6f}'
                    f' | Dense rank: {result["dense_rank"]}'
                    f' | BM25 rank: {result["sparse_rank"]}'
                    f' | IDs: {result["matched_identifiers"]}'
                )

                if (
                    relevant_rank is None
                    and is_relevant(result, case)
                ):

                    relevant_rank = rank

            if relevant_rank == 1:

                top1_hits += 1

            if relevant_rank is not None:

                top3_hits += 1

                reciprocal_ranks.append(
                    1 / relevant_rank
                )

            else:

                reciprocal_ranks.append(0.0)

            print(
                "Relevant document rank:",
                relevant_rank
            )

            print(
                "Latency:",
                round(latency, 4),
                "seconds"
            )

    total = len(TEST_CASES)

    print("\n" + "=" * 65)

    print("HYBRID RETRIEVAL EVALUATION SUMMARY")

    print("Total cases:", total)

    print("Top-1 hits:", top1_hits)

    print("Top-3 hits:", top3_hits)

    print(
        "Hit Rate@1:",
        f"{top1_hits / total:.2%}"
    )

    print(
        "Hit Rate@3:",
        f"{top3_hits / total:.2%}"
    )

    print(
        "MRR@3:",
        round(
            sum(reciprocal_ranks) / total,
            4
        )
    )

    print(
        "Average retrieval latency:",
        round(
            sum(latencies) / total,
            4
        ),
        "seconds"
    )

    print("=" * 65)


if __name__ == "__main__":

    main()
