
from app.database.connection import SessionLocal

from app.workflows.agent_graph import (
    ProcurementAgentGraph
)

from app.workflows.checkpoint_manager import (
    get_checkpoint_saver
)


USER_ID = "persistence_test_user"
ROLE = "procurement_manager"

QUESTION = (
    "Evaluate quotations for 10 desktop computers "
    "with a budget of INR 500000, delivery within "
    "25 days to Hyderabad, verified suppliers only."
)


def verify_safety(result):

    return (
        result.get("human_approval_required") is True
        and result.get("purchase_authorized") is False
        and result.get("payment_authorized") is False
        and result.get("payment_executed") is False
    )


def main():

    print("=" * 65)
    print("PROCUREAI PERSISTENT LANGGRAPH VERIFICATION")
    print("=" * 65)

    results = []

    def check(name, condition):

        results.append(bool(condition))

        print(
            name + ":",
            "PASS" if condition else "FAIL"
        )

    # --------------------------------------------
    # GRAPH INSTANCE 1
    # --------------------------------------------

    print("\nGRAPH INSTANCE 1")

    db = SessionLocal()

    try:

        with get_checkpoint_saver() as saver:

            with ProcurementAgentGraph(
                db,
                checkpointer=saver
            ) as workflow:

                result = workflow.process_request(
                    user_request=QUESTION,
                    user_id=USER_ID,
                    role=ROLE
                )

                thread_id = result["thread_id"]

                print("Thread ID:", thread_id)
                print("Status:", result["status"])

                check(
                    "Workflow paused",
                    result["status"]
                    == "AWAITING_HUMAN_REVIEW"
                )

                check(
                    "Initial safety flags",
                    verify_safety(result)
                )

    finally:

        db.close()

    print("\nGraph instance 1 closed.")
    print("Database connections closed.")

    # --------------------------------------------
    # GRAPH INSTANCE 2
    # --------------------------------------------

    print("\nGRAPH INSTANCE 2")

    db = SessionLocal()

    try:

        with get_checkpoint_saver() as saver:

            with ProcurementAgentGraph(
                db,
                checkpointer=saver
            ) as workflow:

                config = {
                    "configurable": {
                        "thread_id": thread_id
                    }
                }

                snapshot = workflow.graph.get_state(
                    config
                )

                check(
                    "Checkpoint restored",
                    bool(snapshot.values)
                )

                check(
                    "Original identity restored",
                    snapshot.values.get("user_id")
                    == USER_ID
                )

                check(
                    "Pending review restored",
                    "human_review" in snapshot.next
                )

                check(
                    "Procurement route restored",
                    snapshot.values.get("route")
                    == "procurement"
                )

                denied = workflow.resume_review(
                    thread_id=thread_id,
                    decision="acknowledge",
                    user_id="unauthorized_user",
                    role=ROLE
                )

                check(
                    "Unauthorized resume blocked",
                    denied["status"]
                    == "SECURITY_BLOCKED"
                )

                resumed = workflow.resume_review(
                    thread_id=thread_id,
                    decision="acknowledge",
                    user_id=USER_ID,
                    role=ROLE
                )

                print(
                    "\nResumed status:",
                    resumed["status"]
                )

                print(
                    "Review status:",
                    resumed.get("approval_status")
                )

                print(
                    "Execution trace:",
                    resumed.get("execution_trace")
                )

                check(
                    "Persistent workflow resumed",
                    resumed["status"]
                    == "REVIEW_COMPLETED"
                )

                check(
                    "Human review acknowledged",
                    resumed.get("approval_status")
                    == "REVIEW_ACKNOWLEDGED"
                )

                check(
                    "Final safety flags",
                    verify_safety(resumed)
                )

                trace = resumed.get(
                    "execution_trace", []
                )

                check(
                    "Procurement agent not repeated",
                    trace.count("procurement_agent")
                    == 1
                )

                repeated = workflow.resume_review(
                    thread_id=thread_id,
                    decision="acknowledge",
                    user_id=USER_ID,
                    role=ROLE
                )

                check(
                    "Repeated resume prevented",
                    repeated["status"]
                    == "NO_PENDING_REVIEW"
                )

    finally:

        db.close()

    total = len(results)
    passed = sum(results)

    print("\n" + "=" * 65)
    print("PERSISTENCE VERIFICATION SUMMARY")
    print("Total checks:", total)
    print("Passed:", passed)
    print("Failed:", total - passed)
    print("Pass rate:", f"{passed / total:.2%}")
    print("=" * 65)

    if passed != total:

        raise SystemExit(1)


if __name__ == "__main__":

    main()
