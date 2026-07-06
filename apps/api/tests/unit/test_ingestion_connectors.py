import json
from datetime import UTC, date, datetime
from pathlib import Path

from recallgraph_api.ingestion.contracts import FetchWindow
from recallgraph_api.ingestion.cpsc import CPSCRecallConnector
from recallgraph_api.ingestion.openfda import OpenFDADeviceEnforcementConnector
from recallgraph_api.ingestion.sec_edgar import SecCompanySubmissionsConnector
from recallgraph_api.observability.traces import LocalTraceCollector

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "ingestion"
RETRIEVED_AT = datetime(2026, 7, 2, 12, 0, tzinfo=UTC)


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text())


def test_openfda_connector_contract_builds_windowed_request() -> None:
    connector = OpenFDADeviceEnforcementConnector()
    window = FetchWindow(start=date(2024, 1, 1), end=date(2024, 1, 31))

    request = connector.build_request(window=window, cursor=None)

    assert connector.source_name == "openfda_device_enforcement"
    assert connector.source_system == "openfda"
    assert connector.rate_policy.requests_per_minute == 120
    assert request.url == "https://api.fda.gov/device/enforcement.json"
    assert request.params == {
        "search": "report_date:[20240101+TO+20240131]",
        "limit": "100",
        "skip": "0",
    }
    assert request.cursor.offset == 0


def test_openfda_fixture_parses_normalized_recall_records() -> None:
    connector = OpenFDADeviceEnforcementConnector()

    records = connector.parse_records(load_fixture("openfda_device_enforcement.json"), RETRIEVED_AT)

    assert len(records) == 2
    first = records[0]
    assert first.source.source_system == "openfda"
    assert first.source.source_record_id == "device:94567"
    assert first.source.source_url.endswith('search=event_id:"94567"')
    assert first.source.raw_object_uri.startswith("s3://recallgraph-raw/openfda/2026/07/02/")
    assert first.source.idempotency_key.startswith("openfda:device:94567:")
    assert first.company.canonical_name == "Acme Medical Devices LLC"
    assert first.product.name == "Acme infusion pump model IP-100"
    assert first.recall.event_key == "device:94567"
    assert first.recall.title == "Acme infusion pump model IP-100"
    assert first.recall.hazard == "Battery overheating may interrupt therapy."
    assert first.recall.severity == "Class II"
    assert first.recall.event_date == date(2024, 1, 15)


def test_cpsc_connector_contract_builds_windowed_request_with_cursor() -> None:
    connector = CPSCRecallConnector()
    window = FetchWindow(start=date(2024, 3, 1), end=date(2024, 3, 31))

    request = connector.build_request(window=window, cursor=connector.cursor_type(offset=25))

    assert connector.source_name == "cpsc_recalls"
    assert connector.source_system == "cpsc"
    assert connector.rate_policy.requests_per_minute == 60
    assert request.url == "https://www.saferproducts.gov/RestWebServices/Recall"
    assert request.params == {
        "format": "json",
        "RecallDateStart": "2024-03-01",
        "RecallDateEnd": "2024-03-31",
        "PageSize": "25",
        "PageNumber": "2",
    }
    assert request.cursor.offset == 25


def test_cpsc_fixture_parses_normalized_recall_records() -> None:
    connector = CPSCRecallConnector()

    records = connector.parse_records(load_fixture("cpsc_recalls.json"), RETRIEVED_AT)

    assert len(records) == 2
    first = records[0]
    assert first.source.source_system == "cpsc"
    assert first.source.source_record_id == "100001"
    assert first.source.source_url == (
        "https://www.cpsc.gov/Recalls/2024/contoso-electric-scooters-fire-hazard"
    )
    assert first.source.raw_object_uri.startswith("s3://recallgraph-raw/cpsc/2026/07/02/")
    assert first.source.idempotency_key.startswith("cpsc:100001:")
    assert first.company.canonical_name == "Contoso Mobility Co."
    assert first.product.name == "VoltSwift Electric Scooter"
    assert first.product.model_number == "VS-20"
    assert first.recall.event_key == "100001"
    assert first.recall.title == "Contoso Recalls Electric Scooters Due to Fire Hazard"
    assert first.recall.hazard == "Fire: The battery pack can overheat and catch fire."
    assert first.recall.remedy == (
        "Refund: Consumers should stop using the scooter and contact Contoso for a refund."
    )
    assert first.recall.event_date == date(2024, 3, 14)


def test_idempotency_key_changes_only_when_raw_payload_changes() -> None:
    connector = OpenFDADeviceEnforcementConnector()
    payload = load_fixture("openfda_device_enforcement.json")
    record = connector.parse_records(payload, RETRIEVED_AT)[0]

    same_record = connector.parse_records(payload, RETRIEVED_AT)[0]
    changed_payload = load_fixture("openfda_device_enforcement.json")
    changed_payload["results"][0] = {
        **changed_payload["results"][0],
        "reason_for_recall": "Updated recall reason.",
    }
    changed_record = connector.parse_records(changed_payload, RETRIEVED_AT)[0]

    assert same_record.source.idempotency_key == record.source.idempotency_key
    assert same_record.source.content_hash == record.source.content_hash
    assert changed_record.source.idempotency_key != record.source.idempotency_key
    assert changed_record.source.content_hash != record.source.content_hash


def test_sec_company_submissions_connector_requires_cik_and_user_agent_header() -> None:
    connector = SecCompanySubmissionsConnector(cik="320193", user_agent="test-sec-user-agent")
    window = FetchWindow(start=date(2024, 1, 1), end=date(2024, 1, 31))

    request = connector.build_request(window=window, cursor=None)

    assert connector.source_name == "sec_company_submissions"
    assert connector.source_system == "sec_edgar"
    assert connector.rate_policy.requests_per_minute == 600
    assert request.url == "https://data.sec.gov/submissions/CIK0000320193.json"
    assert request.params == {}
    assert request.headers == {"User-Agent": "test-sec-user-agent"}


def test_sec_company_submissions_fixture_parses_filing_records_with_lineage() -> None:
    connector = SecCompanySubmissionsConnector(cik="0000320193")
    collector = LocalTraceCollector(trace_id="trace-sec")

    records = connector.parse_records(
        load_fixture("sec_company_submissions.json"),
        RETRIEVED_AT,
        trace_collector=collector,
    )

    assert len(records) == 2
    first = records[0]
    assert first.source.source_system == "sec_edgar"
    assert first.source.source_record_id == "CIK0000320193:0000320193-24-000123"
    assert first.source.source_url == (
        "https://www.sec.gov/Archives/edgar/data/320193/"
        "000032019324000123/amhi-20240928.htm"
    )
    assert first.source.raw_object_uri.startswith("s3://recallgraph-raw/sec_edgar/2026/07/02/")
    assert first.source.idempotency_key.startswith(
        "sec_edgar:CIK0000320193:0000320193-24-000123:"
    )
    assert first.source.metadata["requires_sec_user_agent"] is True
    assert "test-sec-user-agent" not in json.dumps(first.source.metadata)
    assert first.company.canonical_name == "ACME MEDICAL HOLDINGS INC"
    assert first.company.external_id == "sec_edgar:cik:0000320193"
    assert first.company.metadata["tickers"] == ["AMHI"]
    assert first.filing.accession_number == "0000320193-24-000123"
    assert first.filing.form_type == "10-Q"
    assert first.filing.filing_date == date(2024, 11, 1)
    assert first.filing.report_date == date(2024, 9, 28)
    assert first.filing.primary_document == "amhi-20240928.htm"
    assert collector.as_summary()["operations"] == ["ingestion.parse"]
