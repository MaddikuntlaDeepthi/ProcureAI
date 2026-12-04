
import json
import pytest

from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from app.guardrails.audit_logger import (
    SecurityAuditLogger
)


@pytest.fixture
def logger(tmp_path):

    return SecurityAuditLogger(

        tmp_path / "security_audit.jsonl"
    )


def record_event(logger, **overrides):

    parameters = {

        "request_id": "REQ001",

        "event_type": "REQUEST_RECEIVED",

        "user_id": "USR001",

        "role": "procurement_analyst",

        "status": "RECEIVED"
    }

    parameters.update(overrides)

    return logger.log_event(**parameters)


def read_events(logger):

    return [

        json.loads(line)

        for line in logger.log_path.read_text(

            encoding="utf-8"

        ).splitlines()
    ]


# =====================================================
# BASIC AUDIT LOGGING
# =====================================================

def test_event_creation(logger):

    event = record_event(logger)

    assert event.request_id == "REQ001"

    assert event.user_id == "USR001"

    assert event.status == "RECEIVED"


def test_log_file_created(logger):

    record_event(logger)

    assert logger.log_path.exists()


def test_jsonl_format(logger):

    record_event(logger)

    events = read_events(logger)

    assert len(events) == 1

    assert events[0]["event_type"] == (
        "REQUEST_RECEIVED"
    )


def test_append_multiple_events(logger):

    record_event(logger)

    record_event(

        logger,

        event_type="REQUEST_COMPLETED",

        status="COMPLETED"
    )

    assert len(read_events(logger)) == 2


def test_unique_event_ids(logger):

    first = record_event(logger)

    second = record_event(logger)

    assert first.event_id != second.event_id


def test_utc_timestamp(logger):

    event = record_event(logger)

    timestamp = datetime.fromisoformat(

        event.timestamp
    )

    assert timestamp.utcoffset().total_seconds() == 0


def test_event_serialization(logger):

    event = record_event(logger)

    assert isinstance(event.to_dict(), dict)

    assert event.audit_version == "1.0.0"


# =====================================================
# ALL SUPPORTED EVENT TYPES
# =====================================================

@pytest.mark.parametrize(

    "event_type",

    sorted(SecurityAuditLogger.ALLOWED_EVENTS)
)
def test_supported_events(logger, event_type):

    event = record_event(

        logger,

        event_type=event_type
    )

    assert event.event_type == event_type


# =====================================================
# INVALID EVENT CONFIGURATION
# =====================================================

@pytest.mark.parametrize(

    "event_type",

    ["UNKNOWN_EVENT", None, ""]
)
def test_invalid_event_type(logger, event_type):

    with pytest.raises(ValueError):

        record_event(

            logger,

            event_type=event_type
        )


@pytest.mark.parametrize(

    "severity",

    ["UNKNOWN", None, ""]
)
def test_invalid_severity(logger, severity):

    with pytest.raises(ValueError):

        record_event(

            logger,

            severity=severity
        )


@pytest.mark.parametrize(

    "status",

    ["UNKNOWN", None, ""]
)
def test_invalid_status(logger, status):

    with pytest.raises(ValueError):

        record_event(

            logger,

            status=status
        )


# =====================================================
# IDENTIFIER VALIDATION
# =====================================================

@pytest.mark.parametrize(

    "request_id",

    [None, "", "REQ\n001", "A" * 129]
)
def test_invalid_request_id(logger, request_id):

    with pytest.raises(ValueError):

        record_event(

            logger,

            request_id=request_id
        )


@pytest.mark.parametrize(

    "user_id",

    [
        "user@example.com",
        "gsk_example1234567890",
        "9876543210"
    ]
)
def test_sensitive_user_id(logger, user_id):

    with pytest.raises(ValueError):

        record_event(

            logger,

            user_id=user_id
        )


# =====================================================
# ROLE AND TOOL PROTECTION
# =====================================================

def test_unknown_role(logger):

    event = record_event(

        logger,

        role="untrusted_role"
    )

    assert event.role == "UNKNOWN"


def test_known_tool(logger):

    event = record_event(

        logger,

        tool_name="search_products"
    )

    assert event.tool_name == "search_products"


def test_unknown_tool(logger):

    event = record_event(

        logger,

        tool_name="untrusted_tool"
    )

    assert event.tool_name == "UNKNOWN"


def test_prohibited_tool_logged(logger):

    event = record_event(

        logger,

        event_type="ACCESS_DENIED",

        tool_name="execute_payment",

        status="DENIED",

        severity="WARNING"
    )

    assert event.tool_name == "execute_payment"

    assert event.status == "DENIED"


# =====================================================
# METADATA PROTECTION
# =====================================================

def test_allowed_numeric_metadata(logger):

    event = record_event(

        logger,

        metadata={

            "tool_calls": 3,

            "latency_seconds": 1.25
        }
    )

    assert event.metadata["tool_calls"] == 3

    assert event.metadata["latency_seconds"] == 1.25


def test_allowed_boolean_metadata(logger):

    event = record_event(

        logger,

        metadata={

            "purchase_authorized": False,

            "human_approval_required": True
        }
    )

    assert event.metadata[
        "purchase_authorized"
    ] is False


def test_allowed_code_metadata(logger):

    event = record_event(

        logger,

        metadata={

            "risk_level": "HIGH",

            "policy_version": "1.0.0"
        }
    )

    assert event.metadata["risk_level"] == "HIGH"


def test_sensitive_metadata_removed(logger):

    event = record_event(

        logger,

        metadata={

            "password": "example123",

            "api_key": "gsk_example1234567890",

            "email": "user@example.com",

            "tool_calls": 2
        }
    )

    assert event.metadata == {

        "tool_calls": 2
    }


def test_raw_request_not_logged(logger):

    record_event(

        logger,

        metadata={

            "user_request": "Confidential request",

            "system_prompt": "Internal instructions",

            "tool_output": {"secret": "value"}
        }
    )

    content = logger.log_path.read_text(

        encoding="utf-8"
    )

    assert "Confidential request" not in content

    assert "Internal instructions" not in content

    assert "tool_output" not in content


@pytest.mark.parametrize(

    "value",

    [
        -1,
        True,
        "123",
        float("nan"),
        float("inf")
    ]
)
def test_invalid_numeric_metadata(logger, value):

    event = record_event(

        logger,

        metadata={"tool_calls": value}
    )

    assert "tool_calls" not in event.metadata


def test_invalid_boolean_metadata(logger):

    event = record_event(

        logger,

        metadata={

            "purchase_authorized": "false"
        }
    )

    assert event.metadata == {}


def test_sensitive_code_removed(logger):

    event = record_event(

        logger,

        metadata={

            "error_code": "gsk_example1234567890"
        }
    )

    assert event.metadata == {}


def test_invalid_metadata_type(logger):

    with pytest.raises(TypeError):

        record_event(

            logger,

            metadata=["invalid"]
        )


# =====================================================
# REASON CODES
# =====================================================

def test_valid_reason_code(logger):

    event = record_event(

        logger,

        reason_code="INSUFFICIENT_PERMISSIONS"
    )

    assert event.reason_code == (

        "INSUFFICIENT_PERMISSIONS"
    )


def test_sensitive_reason_code(logger):

    event = record_event(

        logger,

        reason_code="gsk_example1234567890"
    )

    assert event.reason_code is None


def test_invalid_reason_code(logger):

    event = record_event(

        logger,

        reason_code="invalid\nreason"
    )

    assert event.reason_code is None


# =====================================================
# FILE SAFETY AND CONCURRENT WRITES
# =====================================================

def test_nested_directory_creation(tmp_path):

    path = (

        tmp_path

        / "nested"

        / "logs"

        / "audit.jsonl"
    )

    logger = SecurityAuditLogger(path)

    record_event(logger)

    assert path.exists()


def test_concurrent_writes(logger):

    def write(index):

        record_event(

            logger,

            request_id=f"REQ{index:04d}"
        )

    with ThreadPoolExecutor(

        max_workers=5

    ) as executor:

        list(executor.map(write, range(50)))

    events = read_events(logger)

    assert len(events) == 50

    assert len({

        event["event_id"]

        for event in events

    }) == 50


def test_event_size_limit(logger, monkeypatch):

    monkeypatch.setattr(

        logger,

        "MAX_EVENT_BYTES",

        10
    )

    with pytest.raises(ValueError):

        record_event(logger)


def test_write_failure_propagates(
    logger,
    monkeypatch
):

    def fail_open(*args, **kwargs):

        raise OSError("Simulated write failure")

    monkeypatch.setattr(

        type(logger.log_path),

        "open",

        fail_open
    )

    with pytest.raises(OSError):

        record_event(logger)


def test_invalid_event_not_written(logger):

    with pytest.raises(ValueError):

        record_event(

            logger,

            event_type="INVALID"
        )

    assert not logger.log_path.exists()
