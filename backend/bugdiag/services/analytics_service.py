"""Milestone 4.1 defect analytics over submitted reports and historical defects.

All counts are derived from persisted records. Missing agent fields remain Unknown;
semantic clustering is explicitly unavailable when real transformer embeddings are absent.
"""
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import re

from sqlalchemy.orm import Session

from bugdiag.models.submission import BugSubmission
from bugdiag.models.diagnosis import DiagnosisReport
from bugdiag.models.knowledge_base import HistoricalDefect


def _value(mapping: Any, *keys: str, default: str = "Unknown") -> str:
    current = mapping or {}
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key)
    if current is None or current == "":
        return default
    if isinstance(current, (dict, list)):
        return default
    return str(current)


def _counter(counter: Counter) -> List[Dict[str, Any]]:
    return [{"name": str(k), "count": int(v)} for k, v in counter.most_common()]


def _normal_error(text: str) -> str:
    text = re.sub(r'0x[0-9a-fA-F]+|\b\d+\b', '<n>', text or "")
    text = re.sub(r'\s+', ' ', text).strip().lower()
    return text[:180] or "Unknown"


class AnalyticsService:
    SCHEMA_VERSION = "1.0"

    def __init__(self, db: Session):
        self.db = db

    def _records(self, component=None, severity=None, priority=None,
                 exception_type=None, category=None, language=None,
                 start_date=None, end_date=None, source="all") -> List[Dict[str, Any]]:
        rows = (
            self.db.query(BugSubmission, DiagnosisReport)
            .outerjoin(DiagnosisReport, DiagnosisReport.submission_id == BugSubmission.id)
            .order_by(BugSubmission.created_at.desc())
            .all()
        )
        records: List[Dict[str, Any]] = []
        for submission, report in rows:
            if source == "historical":
                continue
            intake = submission.analysis_context
            triage = ((report.triage_result or {}) if report else {}) or (intake.triage_output if intake else {}) or {}
            logs = ((report.log_analysis_result or {}) if report else {}) or (intake.log_analysis_output if intake else {}) or {}
            root = (report.root_cause_result or {}) if report else {}
            duplicate = (report.duplicate_detection_result or {}) if report else {}
            remediation = (report.remediation_result or {}) if report else {}
            created = submission.created_at
            if created and created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            comp = _value(triage, "affected_component", default="Unknown")
            sev = _value(triage, "severity", default=submission.severity or "Unknown")
            pri = _value(triage, "priority", default=submission.priority or "Unknown")
            exc = _value(logs, "exception_type", default="Unknown")
            fix_items = (remediation.get("verified_fixes") or []) + (remediation.get("suggested_fixes") or [])
            fix_titles = [str(item.get("title")) for item in fix_items if isinstance(item, dict) and item.get("title")]
            historical_resolution_values = [
                str(item.get("resolution")).strip().upper() for item in (remediation.get("historical_references") or [])
                if isinstance(item, dict) and item.get("resolution")
            ]
            resolution_text = "; ".join(fix_titles[:3]) or (
                "Historical references: " + ", ".join(historical_resolution_values[:3])
                if historical_resolution_values else "Unknown"
            )
            detected_language = _value(triage, "programming_language", default="Unknown")
            if detected_language.lower() in {"unknown", "general"} and submission.programming_language:
                detected_language = submission.programming_language
            record = {
                "id": submission.id, "source": "submitted",
                "title": submission.title, "created_at": created.isoformat() if created else None,
                "component": comp, "severity": sev, "priority": pri,
                "exception_type": exc,
                "error_pattern": _normal_error(_value(logs, "error_message", default=submission.error_logs or submission.stack_trace or "")),
                "root_cause": _value(root, "identified_root_cause"),
                "duplicate_status": _value(duplicate, "classification", default="Unknown"),
                "is_duplicate": bool(duplicate.get("is_duplicate", False)),
                "resolution": resolution_text,
                "resolution_statuses": historical_resolution_values,
                "remediation_titles": fix_titles,
                "status": submission.status or "Unknown",
                "diagnosis_status": report.status if report else "not_run",
                "category": _value(triage, "category"),
                "programming_language": detected_language,
                "text": " ".join(filter(None, [
                    submission.title, submission.description, submission.stack_trace,
                    submission.error_logs, _value(logs, "exception_type", default=""),
                    _value(logs, "error_message", default=""),
                    _value(root, "identified_root_cause", default=""),
                ])),
            }
            if component and component.lower() not in comp.lower(): continue
            if severity and severity.lower() != sev.lower(): continue
            if priority and priority.lower() != pri.lower(): continue
            if exception_type and exception_type.lower() not in exc.lower(): continue
            if category and category.lower() not in record["category"].lower(): continue
            if language and language.lower() not in record["programming_language"].lower(): continue
            if start_date and (not created or created.date() < start_date): continue
            if end_date and (not created or created.date() > end_date): continue
            records.append(record)

        if source in ("all", "historical"):
            historical = self.db.query(HistoricalDefect).all()
            for defect in historical:
                created = defect.original_created_at or defect.created_at
                if created and created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                if start_date and (not created or created.date() < start_date): continue
                if end_date and (not created or created.date() > end_date): continue
                # Historical source schemas do not consistently contain severity,
                # priority, component, or exception metadata; don't infer these.
                record = {
                    "id": defect.id, "source": "historical",
                    "title": defect.title, "created_at": created.isoformat() if created else None,
                    "component": "Unknown", "severity": "Unknown", "priority": "Unknown",
                    "exception_type": "Unknown",
                    "error_pattern": _normal_error(defect.stack_trace or defect.title),
                    "root_cause": "Unknown", "duplicate_status": "Historical record",
                    "is_duplicate": False, "resolution": defect.resolution or "Unknown",
                    "status": defect.status or "Unknown", "category": "Unknown",
                    "text": " ".join(filter(None, [defect.title, defect.description, defect.stack_trace, defect.resolution])),
                }
                # Attribute filters apply to submitted diagnosis metadata only.
                if component or severity or priority or exception_type:
                    continue
                records.append(record)
        if source == "submitted":
            return records
        return records

    def get_analytics(self, component=None, severity=None, priority=None,
                      exception_type=None, category=None, language=None,
                      start_date=None, end_date=None, source="all",
                      include_clusters=True) -> Dict[str, Any]:
        records = self._records(component, severity, priority, exception_type,
                                category, language, start_date, end_date, source)
        submitted = [r for r in records if r["source"] == "submitted"]
        historical_count = sum(r["source"] == "historical" for r in records)

        severity_counts = Counter(r["severity"] for r in submitted)
        priority_counts = Counter(r["priority"] for r in submitted)
        component_counts = Counter(r["component"] for r in submitted)
        exception_counts = Counter(r["exception_type"] for r in submitted)
        root_counts = Counter(r["root_cause"] for r in submitted if r["root_cause"] != "Unknown")
        error_counts = Counter(r["error_pattern"] for r in submitted if r["error_pattern"] != "Unknown")
        duplicate_counts = Counter(r["duplicate_status"] for r in submitted)
        remediation_counts = Counter(
            title for record in submitted for title in record.get("remediation_titles", [])
        )
        resolution_status_counts = Counter(
            status for record in submitted for status in record.get("resolution_statuses", [])
        )
        category_counts = Counter(r["category"] for r in submitted)
        trend = Counter()
        component_trends = Counter()
        category_trends = Counter()
        for record in submitted:
            if record["created_at"]:
                month = record["created_at"][:7]
                trend[month] += 1
                component_trends[(month, record["component"])] += 1
                category_trends[(month, record["category"])] += 1

        def trend_direction(counter, field_name):
            groups = {}
            for (month, label), count in counter.items():
                groups.setdefault(label, {})[month] = count
            results = []
            for label, monthly in groups.items():
                months = sorted(monthly)
                if len(months) < 2:
                    direction = "insufficient_history"
                elif monthly[months[-1]] > monthly[months[-2]]:
                    direction = "increasing"
                elif monthly[months[-1]] < monthly[months[-2]]:
                    direction = "decreasing"
                else:
                    direction = "stable"
                results.append({field_name: label, "direction": direction,
                                "latest_month": months[-1],
                                "latest_count": monthly[months[-1]],
                                "previous_month": months[-2] if len(months) > 1 else None,
                                "previous_count": monthly[months[-2]] if len(months) > 1 else None})
            return sorted(results, key=lambda item: item.get("latest_count", 0), reverse=True)

        clusters, cluster_status = self._semantic_clusters(records) if include_clusters else ([], "not_requested")
        recurring = lambda c: [item for item in _counter(c) if item["count"] >= 2 and item["name"] != "Unknown"]
        return {
            "schema_version": self.SCHEMA_VERSION,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "filters": {
                "component": component, "severity": severity, "priority": priority,
                "exception_type": exception_type, "category": category,
                "language": language,
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None,
                "source": source,
            },
            "summary": {
                "total_submissions": len(submitted),
                "diagnosed_submissions": sum(1 for r in submitted if r.get("diagnosis_status") in {"completed", "partial"}),
                "historical_records_in_scope": historical_count,
                "recurring_components": len(recurring(component_counts)),
                "recurring_error_patterns": len(recurring(error_counts)),
                "known_root_cause_records": sum(root_counts.values()),
                "duplicate_submissions": sum(1 for r in submitted if r["is_duplicate"]),
            },
            "distributions": {
                "severity": _counter(severity_counts), "priority": _counter(priority_counts),
                "components": _counter(component_counts), "exception_types": _counter(exception_counts),
                "root_causes": _counter(root_counts), "error_patterns": _counter(error_counts),
                "duplicate_status": _counter(duplicate_counts), "remediation_patterns": _counter(remediation_counts),
                "resolution_statuses": _counter(resolution_status_counts),
                "categories": _counter(category_counts),
            },
            "recurring_patterns": {
                "components": recurring(component_counts), "error_patterns": recurring(error_counts),
                "exception_types": recurring(exception_counts), "root_causes": recurring(root_counts),
                "remediation_patterns": recurring(remediation_counts),
            },
            "trends": {
                "monthly_frequency": [{"month": k, "count": v} for k, v in sorted(trend.items())],
                "component_monthly_frequency": [{"month": k[0], "component": k[1], "count": v}
                                                for k, v in sorted(component_trends.items())],
                "category_monthly_frequency": [{"month": k[0], "category": k[1], "count": v}
                                               for k, v in sorted(category_trends.items())],
                "component_directions": trend_direction(component_trends, "component"),
                "category_directions": trend_direction(category_trends, "category"),
            },
            "semantic_clusters": clusters,
            "semantic_clustering_status": cluster_status,
            "records": [{k: v for k, v in r.items() if k != "text"} for r in submitted],
            "data_notes": [
                "Severity, priority, component, exception, root cause, and duplicate fields are calculated from submitted bug records and persisted intake/diagnosis outputs; diagnosed_submissions counts completed or partial full diagnosis reports.",
                "Historical dataset records are counted separately; fields absent from their source schema are not inferred.",
                "Recurring means at least two records share the normalized value.",
                "Monthly trends use submission timestamps; historical records are not mixed into submitted-bug trend counts.",
                "Root-cause and remediation statistics include only available persisted diagnosis output; remediation patterns count actual suggested/verified fix titles, and resolution statuses come from historical references.",
            ],
        }

    def _semantic_clusters(self, records: List[Dict[str, Any]]):
        """Greedy cosine-similarity clusters over real SentenceTransformer embeddings."""
        candidates = [r for r in records if r.get("text", "").strip()]
        if len(candidates) < 2:
            return [], "insufficient_records"
        try:
            from bugdiag.embeddings.factory import get_embedding_model
            model = get_embedding_model()
            if getattr(model, "using_fallback", False):
                return [], "unavailable_fallback_embeddings_not_semantic"
            import numpy as np
            vectors = np.asarray(model.encode_batch([r["text"][:5000] for r in candidates]), dtype=np.float32)
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            vectors = vectors / np.maximum(norms, 1e-12)
            threshold = 0.78
            assigned = set()
            clusters = []
            for i, record in enumerate(candidates):
                if i in assigned: continue
                similarities = vectors @ vectors[i]
                members = [j for j, score in enumerate(similarities) if j not in assigned and float(score) >= threshold]
                if len(members) < 2: continue
                assigned.update(members)
                member_records = [candidates[j] for j in members]
                clusters.append({
                    "cluster_id": f"semantic-{len(clusters)+1}",
                    "label": member_records[0]["title"][:100],
                    "member_count": len(members),
                    "similarity_threshold": threshold,
                    "members": [{"id": m["id"], "source": m["source"], "title": m["title"]} for m in member_records],
                })
            return clusters, "available" if clusters else "no_clusters_above_threshold"
        except Exception:
            return [], "embedding_service_unavailable"
