import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class RedactionSegment:
    start_sec: float
    end_sec: float
    entity_type: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "start_sec": self.start_sec,
            "end_sec": self.end_sec,
            "entity_type": self.entity_type
        }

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
        self._software_version: str = "3.0.0"

    def save_report(self, results: list[RedactResult], output_dir: str | Path) -> None:
        """
        Save the report in the same dir of the censored files.

        Params:
            results (list[RedactResult]): list of RedactResult objects
            output_dir (str) : output dir of the compliance file
        """
        report = self.generate_report(results)
        if report is None:
            return
        
        timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        target_dir = Path(output_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        report_path = target_dir / f"compliance_{timestamp}.json"

        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

        print(f"📄 Compliance report saved at {report_path}")

    def generate_report(self, results: list[RedactResult]) -> dict | None:
        """
        Generate a compliance JSON report.
        
        Params:
            results (list[RedactResult]): list of RedactResult objects
        """
        if not results:
            return None

        timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

        if len(results) == 1:
            res = results[0]
            audit_info = {
                "timestamp": timestamp,
                "software_version": self._software_version,
                "original_file": res.filename,
                "censored_file": res.censored_path
            }
            redactions = [redaction.to_dict() for redaction in res.redactions]
        else:
            audit_info = {
                "timestamp": timestamp,
                "software_version": self._software_version,
                "original_file": [res.filename for res in results],
                "censored_file": [res.censored_path for res in results]
            }
            redactions = [
                [redaction.to_dict() for redaction in res.redactions]
                for res in results
            ]

        return {
            "audit_info": audit_info,
            "redactions": redactions
        }

    def merge_redactions(
            self, 
            sorted_indices: list[int], 
            index_interval: dict[int, tuple[float, float]], 
            index_labels: dict[int, str], 
            gap_threshold: float = 0.5
    ) -> list[RedactionSegment]:
        """
        Merge all the redactions inside a list of RedactionSegment. Which contains the start and end seconds of every sensitive word and the word label

        Params:
            sorted_indices (list[int]) : list of all sorted indices
            index_interval (dict[int, tuple[float, float]]) : indices with associated interval stard and end seconds
            index_labels (dict[int, str]) : each index with the associated label
            gap_threshold (float) : threshold to merge overlapping redactions
        
        Returns:
            redactions (list[RedactionSegment]) : start and end seconds of every sensitive word and the word label
        """

        merged_redactions: list[RedactionSegment] = []
        current_redaction: RedactionSegment | None = None

        for idx in sorted_indices:
            start_sec, end_sec = index_interval[idx]
            entity_type = index_labels.get(idx, "UNKNOWN")

            if current_redaction is None:
                current_redaction = RedactionSegment(
                    start_sec = start_sec,
                    end_sec = end_sec,
                    entity_type = entity_type,
                )
            elif (
                current_redaction.entity_type == entity_type 
                and start_sec - current_redaction.end_sec < gap_threshold
            ):
                current_redaction.end_sec = end_sec
            else:
                merged_redactions.append(current_redaction)
                current_redaction = RedactionSegment(
                    start_sec = start_sec,
                    end_sec = end_sec,
                    entity_type = entity_type,
                )

        if current_redaction is not None:
            merged_redactions.append(current_redaction)

        return merged_redactions