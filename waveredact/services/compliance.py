import json
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True, slots=True)
class RedactionSegment:
    start_sec: float
    end_sec: float
    entity_type: str

@dataclass(frozen=True, slots=True)
class RedactResult:
    filename: str
    censored_path: str
    sensitive_words: list[str]
    redactions: list[RedactionSegment]

class ComplianceManager:
    """
    Service responsible for generating compliance reports for the privacy pipeline.
    """
    def __init__(self):
        self.software_version: str = "2.2.1"

    def save_report(self, results: list[RedactResult], output_dir: str) -> str:
        timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        report_path = output_dir + f"/compliance_{timestamp}.json"
        self.generate_report(results, str(report_path))
        return report_path

    def generate_report(self, results: list[RedactResult], output_path: str):
        """
        Generate a compliance JSON report.
        
        Params:
            results (list[RedactResult]): list of RedactResult objects
            output_path (str): file path where the report should be saved
        """
        if not results:
            return

        if len(results) == 1:
            res = results[0]
            audit_info = {
                "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "software_version": self.software_version,
                "original_file": res.filename,
                "censored_file": res.censored_path
            }
            redactions = res.redactions
        else:
            audit_info = {
                "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "software_version": self.software_version,
                "original_file": [res.filename for res in results],
                "censored_file": [res.censored_path for res in results]
            }
            redactions = [res.redactions for res in results]

        report = {
            "audit_info": audit_info,
            "redactions": redactions
        }
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    def merge_redactions(
            self, 
            sorted_indices: list[int], 
            index_interval: dict[int, tuple[float, float]], 
            index_labels: dict[int, str], 
            gap_threshold: float = 0.5
    ) -> list[RedactionSegment]:

        merged_redactions = []
        current_redaction = None

        for idx in sorted_indices:
            start_sec, end_sec = index_interval[idx]
            entity_type = index_labels.get(idx, "UNKNOWN")

            if current_redaction is None:
                current_redaction = {
                    "start_sec": start_sec,
                    "end_sec": end_sec,
                    "entity_type": entity_type,
                }
            else:
                if current_redaction["entity_type"] == entity_type and (
                    start_sec - current_redaction["end_sec"] < gap_threshold
                ):
                    current_redaction["end_sec"] = end_sec
                else:
                    merged_redactions.append(current_redaction)
                    current_redaction = {
                        "start_sec": start_sec,
                        "end_sec": end_sec,
                        "entity_type": entity_type,
                    }

            if current_redaction:
                merged_redactions.append(current_redaction)

        return merged_redactions