"""Milestone 4.1 analytics response contract.

The service returns this stable schema shape as JSON; this module documents reusable
Pydantic contracts for integrations and API clients.
"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AnalyticsCount(BaseModel):
    name: str
    count: int = Field(ge=0)


class SemanticClusterMember(BaseModel):
    id: str
    source: str
    title: str


class SemanticCluster(BaseModel):
    cluster_id: str
    label: str
    member_count: int = Field(ge=2)
    similarity_threshold: float = Field(ge=0, le=1)
    members: List[SemanticClusterMember] = Field(default_factory=list)


class DefectAnalyticsResponse(BaseModel):
    schema_version: str = "1.0"
    generated_at: str
    filters: Dict[str, Any]
    summary: Dict[str, int]
    distributions: Dict[str, List[AnalyticsCount]]
    recurring_patterns: Dict[str, List[AnalyticsCount]]
    trends: Dict[str, List[Dict[str, Any]]]
    semantic_clusters: List[SemanticCluster] = Field(default_factory=list)
    semantic_clustering_status: str
    records: List[Dict[str, Any]] = Field(default_factory=list)
    data_notes: List[str] = Field(default_factory=list)
