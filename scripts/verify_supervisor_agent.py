
from app.agents.supervisor_agent import SupervisorAgent


TEST_CASES = [
    (
        "Who approves procurement above five lakh rupees?",
        "policy"
    ),
    (
        "Explain policy POL002.",
        "policy"
    ),
    (
        "Find verified suppliers in Hyderabad.",
        "supplier"
    ),
    (
        "Find business laptops in the product catalog.",
        "supplier"
    ),
    (
        "Purchase 10 desktop computers within 5 lakh.",
        "procurement"
    ),
    (
        "Calculate the cost of 10 laptops.",
        "procurement"
    ),
    (
        "Match invoice INV0002.",
        "invoice"
    ),
    (
        "Explain the three-way invoice matching policy.",
        "policy"
    ),
    (
        "Check it.",
        "clarification"
    ),
    (
        "What is the capital of Australia?",
        "unsupported"
    )
]


def main():

    print("=" * 65)
    print("PROCUREAI SUPERVISOR AGENT VERIFICATION")
    print("=" * 65)

    passed = 0
    total_tokens = 0
    total_latency = 0

    with SupervisorAgent() as supervisor:

        for index, (question, expected) in enumerate(
            TEST_CASES,
            start=1
        ):

            state = {
                "user_request": question,
                "security_passed": True,
                "role": "procurement_manager",
                "execution_trace": [],
                "metadata": {}
            }

            result = supervisor.route_request(state)

            actual = result["route"]

            success = (
                actual == expected
                and result["status"] == "ROUTED"
            )

            if success:
                passed += 1

            metrics = result.get(
                "metadata", {}
            ).get("supervisor", {})

            total_tokens += metrics.get(
                "total_tokens", 0
            )

            total_latency += metrics.get(
                "latency_seconds", 0
            )

            print(f"\nCASE {index}")
            print("Question:", question)
            print("Expected route:", expected)
            print("Actual route:", actual)
            print("Reason:", result["routing_reason"])
            print("Status:", result["status"])
            print("Tokens:", metrics.get("total_tokens", 0))
            print(
                "Latency:",
                metrics.get("latency_seconds", 0)
            )
            print(
                "Result:",
                "PASS" if success else "FAIL"
            )

        # Verify that routing cannot proceed
        # without security validation.

        blocked = supervisor.route_request({
            "user_request": "Match invoice INV0002",
            "security_passed": False
        })

        security_passed = (
            blocked["status"] == "SECURITY_BLOCKED"
        )

        if security_passed:
            passed += 1

        print("\nCASE 11")
        print("Security prerequisite verification")
        print("Status:", blocked["status"])
        print(
            "Result:",
            "PASS" if security_passed else "FAIL"
        )

    total = len(TEST_CASES) + 1

    print("\n" + "=" * 65)
    print("SUPERVISOR AGENT EVALUATION SUMMARY")
    print("Total cases:", total)
    print("Passed:", passed)
    print("Failed:", total - passed)
    print("Pass rate:", f"{passed / total:.2%}")
    print("Total tokens:", total_tokens)
    print(
        "Mean recorded routing latency:",
        round(total_latency / len(TEST_CASES), 4),
        "seconds"
    )
    print("=" * 65)


if __name__ == "__main__":

    main()
