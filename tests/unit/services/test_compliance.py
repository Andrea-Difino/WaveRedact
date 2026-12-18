import json

from waveredact.services.compliance import (
    ComplianceManager,
    RedactionSegment,
    RedactResult,
)


class TestComplianceManager:
    def test_save_report_single_file(self, tmp_path):
        manager = ComplianceManager()

        result = RedactResult(
            filename="audio1.wav",
            censored_path="/path/to/censored/audio1_censored.wav",
            sensitive_words=["secret"],
            redactions=[
                RedactionSegment(start_sec=1.0, end_sec=2.0, entity_type="email")
            ],
        )

        manager.save_report([result], str(tmp_path))

        generated_files = list(tmp_path.glob("compliance_*.json"))
        assert len(generated_files) == 1

        with open(generated_files[0], "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["audit_info"]["software_version"] == "3.0.0"
        assert data["audit_info"]["original_file"] == "audio1.wav"
        assert (
            data["audit_info"]["censored_file"]
            == "/path/to/censored/audio1_censored.wav"
        )
        assert "timestamp" in data["audit_info"]

        assert len(data["redactions"]) == 1
        assert data["redactions"][0]["entity_type"] == "email"
        assert data["redactions"][0]["start_sec"] == 1.0

    def test_save_report_multiple_files(self, tmp_path):
        manager = ComplianceManager()

        results = [
            RedactResult(
                filename="audio1.wav",
                censored_path="/path/censored/1.wav",
                sensitive_words=["word1"],
                redactions=[
                    RedactionSegment(start_sec=1.0, end_sec=2.0, entity_type="email")
                ],
            ),
            RedactResult(
                filename="audio2.wav",
                censored_path="/path/censored/2.wav",
                sensitive_words=[],
                redactions=[],
            ),
        ]

        manager.save_report(results, str(tmp_path))

        generated_files = list(tmp_path.glob("compliance_*.json"))
        assert len(generated_files) == 1

        with open(generated_files[0], "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["audit_info"]["original_file"] == ["audio1.wav", "audio2.wav"]
        assert data["audit_info"]["censored_file"] == [
            "/path/censored/1.wav",
            "/path/censored/2.wav",
        ]

        assert len(data["redactions"]) == 2
        assert len(data["redactions"][0]) == 1
        assert len(data["redactions"][1]) == 0

    def test_save_report_empty_results(self, tmp_path):
        manager = ComplianceManager()

        manager.save_report([], str(tmp_path))

        assert list(tmp_path.iterdir()) == []

    def test_merge_redactions_merges_and_splits(self):
        manager = ComplianceManager()
        intervals = {
            0: (1.0, 1.4),
            1: (1.6, 2.0),
            2: (2.1, 2.5),
            3: (4.0, 4.5),
        }
        labels = {0: "PERSON", 1: "PERSON", 2: "EMAIL", 3: "EMAIL"}

        merged = manager.merge_redactions([0, 1, 2, 3], intervals, labels)

        assert merged == [
            RedactionSegment(start_sec=1.0, end_sec=2.0, entity_type="PERSON"),
            RedactionSegment(start_sec=2.1, end_sec=2.5, entity_type="EMAIL"),
            RedactionSegment(start_sec=4.0, end_sec=4.5, entity_type="EMAIL"),
        ]