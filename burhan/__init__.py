"""Burhan — The Evidence Kernel."""

from burhan.al_mizan import AlMizanGovernance, EvidenceAssessment, EvidenceDecision, EvidenceItem
from burhan.cognitive_kernel import CognitiveEvidenceKernel
from burhan.cognitive_cycle import CognitiveCycleCoordinator
from burhan.integration_sdk import CognitiveIntegrationSDK
from burhan.qms_methqal import QMSMethqal
from burhan.gate import BurhanGate, GateDecision, GateVerdict
from burhan.verification import SemanticVerdict, make_llm_semantic_checker, verify
from burhan.embodied import EmbodiedDecision, EmbodiedFeedback, EmbodiedObservation, UniversalEmbodiedAdapter
from burhan.covenant import CovenantAuditEvent, CovenantKernel, CovenantVerdict
from burhan.covenant_audit import SQLiteAuditStore
from burhan.runtime_invariants import FilePolicyProvider, PolicyProvider, PolicyProviderError
from burhan.anti_stuck import AntiStuckMonitor
from burhan.audit import AuditTrail
from burhan.beliefs import BeliefStore, EvidenceTracker
from burhan.brain import Brain, NPCBrain, act, observe, think
from burhan.discovery import DiscoveredLaw, LawTerm, SymbolicLawDiscovery
from burhan.experiment_selection import ExperimentRecommendation, recommend_discriminating_experiments
from burhan.scheduler import StaggeredScheduler
from burhan.homeostasis import HomeostasisController, HomeostasisState
from burhan.meta import MetaIntervention, MetaMonitor
from burhan.native_bridge import NativeBatchRunner, NativeNPCBrain, is_native_available
from burhan.navigator import Navigator, PlanResult
from burhan.prediction import PredictionEngine
from burhan.registry import ToolRegistry
from burhan.universal_agent import AgentTool, OpenAICompatibleChatAdapter, UniversalAgentBrain
from burhan.portable_memory import PortableMemorySDK
from burhan.semantic_understanding import (
    CrossLingualSemanticBridge, SemanticContextResolver, SemanticEntity,
    SemanticFrame, SemanticIntent, SemanticRelation,
    UniversalSemanticUnderstanding,
)
from burhan.semantic_reasoning import InferenceRule, RuleAtom, SemanticReasoner
from burhan.knowledge_ledger import TemporalKnowledgeLedger
from burhan.entity_identity import EntityIdentityLedger
from burhan.self_model import SelfModel
from burhan.types import (
    ActionType, BeliefCell, BudgetConfig, CellPerception, Coord, NPCCommand,
    OverlayType, SignClaim, SourceTrust, SourceType, TileType, WorldObservation,
)
from burhan.tii import (
    TIIEngine, TII20, UniversalCognitiveArchitecture, MemoryEngine,
    KnowledgeGraphEngine, EvidenceIntelligence, TemporalStateEngine,
    ScenarioEngine, PredictionLedger, DecisionEngine, ExecutionEngine,
    MetaCognitionEngine, Evidence, KnowledgeNode, Relationship, Prediction,
    Decision,
)

__version__ = "2.0.0"
__old_name__ = "sentience"

AgentBrain = UniversalAgentBrain
from burhan.truth.verifier import TruthVerifier
from burhan.unified_kernel import UnifiedCognitiveKernel, UnifiedCycleResult
from burhan.multi_agent_governance import AgentRole, GovernanceError, MultiAgentGovernance, ROLE_CATALOG
from burhan.evidence_ingestion import EvidenceIngestionError, EvidenceIngestionGateway
from burhan.evidence_store import EvidenceStoreError, SQLiteEvidenceStore
from burhan.evidence_extractors import EvidenceExtractionError, extract_text
from burhan.evidence_sources import EvidenceSourceError, EvidenceSourcePayload, HTTPJSONSourceConnector
from burhan.evidence_pipeline import EvidencePipelineError, EvidenceSourceIngestionPipeline

__all__ = [
    "UnifiedCognitiveKernel", "UnifiedCycleResult",
    "AgentRole", "GovernanceError", "MultiAgentGovernance", "ROLE_CATALOG",
    "EvidenceIngestionError", "EvidenceIngestionGateway",
    "EvidenceStoreError", "SQLiteEvidenceStore",
    "EvidenceExtractionError", "extract_text", "EvidenceSourceError",
    "EvidenceSourcePayload", "HTTPJSONSourceConnector",
    "EvidencePipelineError", "EvidenceSourceIngestionPipeline",
    "CognitiveEvidenceKernel", "CognitiveCycleCoordinator", "CognitiveIntegrationSDK", "SemanticFrame", "SemanticEntity", "SemanticRelation", "SemanticIntent",
    "SemanticContextResolver", "CrossLingualSemanticBridge",
    "UniversalSemanticUnderstanding",
    "AgentBrain", "PortableMemorySDK", "QMSMethqal", "BurhanGate", "GateDecision", "GateVerdict", "TruthVerifier", "CovenantKernel", "CovenantVerdict",
    "CovenantAuditEvent", "SQLiteAuditStore", "PolicyProvider", "FilePolicyProvider", "PolicyProviderError", "UniversalEmbodiedAdapter",
    "EmbodiedObservation", "EmbodiedDecision", "EmbodiedFeedback",
    "AlMizanGovernance", "EvidenceAssessment", "EvidenceDecision", "EvidenceItem",
    "verify", "SemanticVerdict", "make_llm_semantic_checker",
    "SymbolicLawDiscovery", "DiscoveredLaw", "LawTerm",
    "ExperimentRecommendation", "recommend_discriminating_experiments",
    "TIIEngine", "UniversalAgentBrain", "OpenAICompatibleChatAdapter", "AgentTool",
    "TII20", "UniversalCognitiveArchitecture", "MemoryEngine",
    "KnowledgeGraphEngine", "EvidenceIntelligence", "TemporalStateEngine",
    "ScenarioEngine", "PredictionLedger", "DecisionEngine", "ExecutionEngine",
    "MetaCognitionEngine", "Evidence", "KnowledgeNode", "Relationship",
    "Prediction", "Decision", "NPCBrain", "Brain", "AuditTrail", "observe",
    "think", "act", "NativeNPCBrain", "NativeBatchRunner", "is_native_available",
    "StaggeredScheduler", "BeliefStore", "EvidenceTracker",
    "HomeostasisController", "HomeostasisState", "Navigator", "PlanResult",
    "AntiStuckMonitor", "PredictionEngine", "SelfModel", "MetaMonitor",
    "MetaIntervention", "ToolRegistry", "ActionType", "BeliefCell", "BudgetConfig",
    "CellPerception", "Coord", "NPCCommand", "OverlayType", "SignClaim",
    "SourceTrust", "SourceType", "TileType", "WorldObservation",
    "InferenceRule", "RuleAtom", "SemanticReasoner", "TemporalKnowledgeLedger",
    "EntityIdentityLedger",
]
