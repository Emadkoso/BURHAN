"""Governed multi-agent control plane for BURHAN.

This module schedules and audits agent work. It does not create model instances,
execute tools, merge code, or grant external authority.
"""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class AgentRole:
    key: str
    title: str
    capabilities: Tuple[str, ...]


ROLE_CATALOG: Tuple[AgentRole, ...] = (
    AgentRole("coordinator", "Coordination", ("task_decomposition", "scheduling")),
    AgentRole("core_engineer", "Core Engineering", ("architecture", "implementation")),
    AgentRole("researcher", "Research and Evaluation", ("research", "benchmark_design")),
    AgentRole("adversarial_tester", "Adversarial Testing", ("threat_modeling", "adversarial_testing")),
    AgentRole("evidence_auditor", "Evidence and Provenance", ("evidence_review", "provenance_audit", "independent_review")),
    AgentRole("integrator", "Integration and Runtime", ("integration", "runtime_validation")),
    AgentRole("documentarian", "Documentation", ("documentation", "developer_experience")),
    AgentRole("independent_reviewer", "Independent Review", ("independent_review", "code_review")),
    AgentRole("security_reviewer", "Security", ("security_review", "threat_modeling", "independent_review")),
    AgentRole("release_engineer", "Release and Quality", ("release_validation", "quality_assurance")),
)


class GovernanceError(ValueError):
    """Raised when a requested operation violates governance policy."""


class MultiAgentGovernance:
    """Deterministic, provider-neutral control plane for up to 100 agent slots.

    Agent slots are identities and capability assignments, not running LLMs.
    A host application must supply model workers and retain execution authority.
    Mutating calls are process-local and must be serialized by the host.
    """

    ACTIVE_STATUSES = frozenset(("assigned", "review_required", "conflict"))
    TASK_STATUSES = frozenset((
        "queued", "assigned", "review_required", "conflict",
        "changes_requested", "rejected", "accepted",
        "merge_authorized", "merged", "merge_failed",
    ))

    def __init__(
        self,
        agent_count: int = 10,
        max_agents: int = 100,
        max_active_tasks_per_agent: int = 2,
        host_authorizer: Optional[Callable[[str, str], bool]] = None,
    ) -> None:
        if isinstance(agent_count, bool) or not isinstance(agent_count, int):
            raise GovernanceError("agent_count must be an integer")
        if isinstance(max_agents, bool) or not isinstance(max_agents, int):
            raise GovernanceError("max_agents must be an integer")
        if agent_count < 1 or max_agents < 1 or agent_count > max_agents or max_agents > 100:
            raise GovernanceError("agent_count must be 1..max_agents and max_agents cannot exceed 100")
        if (isinstance(max_active_tasks_per_agent, bool)
                or not isinstance(max_active_tasks_per_agent, int)
                or max_active_tasks_per_agent < 1):
            raise GovernanceError("max_active_tasks_per_agent must be a positive integer")

        self.max_agents = max_agents
        self.max_active_tasks_per_agent = max_active_tasks_per_agent
        self._host_authorizer = host_authorizer
        self._agents: Dict[str, Dict[str, Any]] = {}
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._conflicts: List[Dict[str, str]] = []
        self._events: List[Dict[str, Any]] = []
        self._head_hash = "0" * 64

        for index in range(agent_count):
            role = ROLE_CATALOG[index % len(ROLE_CATALOG)]
            sequence = 1 + index // len(ROLE_CATALOG)
            agent_id = "%s-%03d" % (role.key, sequence)
            self._agents[agent_id] = {
                "agent_id": agent_id,
                "role": role.key,
                "title": role.title,
                "capabilities": list(role.capabilities),
                "status": "registered",
            }
        self._record("roster_created", {
            "agent_count": agent_count,
            "max_agents": max_agents,
            "roles": [agent["role"] for agent in self._agents.values()],
        })

    def scale_roster(self, target_count: int) -> Dict[str, Any]:
        """Grow the roster deterministically; existing identities are preserved."""
        if isinstance(target_count, bool) or not isinstance(target_count, int):
            raise GovernanceError("target_count must be an integer")
        if target_count < len(self._agents) or target_count > self.max_agents:
            raise GovernanceError("target_count must grow the roster and stay within max_agents")
        for index in range(len(self._agents), target_count):
            role = ROLE_CATALOG[index % len(ROLE_CATALOG)]
            sequence = 1 + index // len(ROLE_CATALOG)
            agent_id = "%s-%03d" % (role.key, sequence)
            if agent_id in self._agents:
                raise GovernanceError("agent identity collision")
            self._agents[agent_id] = {
                "agent_id": agent_id,
                "role": role.key,
                "title": role.title,
                "capabilities": list(role.capabilities),
                "status": "registered",
            }
        self._record("roster_scaled", {"agent_count": target_count})
        return self.roster()

    def roster(self) -> Dict[str, Any]:
        counts: Dict[str, int] = {}
        for agent in self._agents.values():
            counts[agent["role"]] = counts.get(agent["role"], 0) + 1
        return {
            "agent_count": len(self._agents),
            "max_agents": self.max_agents,
            "role_counts": counts,
            "agents": deepcopy(list(self._agents.values())),
        }

    def create_task(
        self,
        task_id: str,
        title: str,
        required_capabilities: Sequence[str],
        risk: str = "medium",
        description: str = "",
    ) -> Dict[str, Any]:
        if not isinstance(task_id, str) or not task_id.strip():
            raise GovernanceError("task_id is required")
        if task_id in self._tasks:
            raise GovernanceError("task_id already exists")
        if not isinstance(title, str) or not title.strip():
            raise GovernanceError("title is required")
        if risk not in ("low", "medium", "high", "critical"):
            raise GovernanceError("risk must be low, medium, high, or critical")
        capabilities = self._normalize_strings(
            required_capabilities, "required_capabilities", required=True
        )
        self._tasks[task_id] = {
            "task_id": task_id,
            "title": title,
            "description": str(description),
            "required_capabilities": capabilities,
            "risk": risk,
            "status": "queued",
            "assigned_agent": None,
            "reviewer": None,
            "result": None,
            "review": None,
            "reviews": [],
            "merge_authorized_by": None,
            "merged_by": None,
        }
        self._record("task_created", {
            "task_id": task_id, "risk": risk, "required_capabilities": capabilities,
        })
        return deepcopy(self._tasks[task_id])

    def assign_task(self, task_id: str, agent_id: Optional[str] = None) -> Dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "queued":
            raise GovernanceError("only queued tasks can be assigned")
        eligible = [
            agent for agent in self._agents.values()
            if set(task["required_capabilities"]).issubset(set(agent["capabilities"]))
            and self._active_count(agent["agent_id"]) < self.max_active_tasks_per_agent
        ]
        if agent_id is not None:
            eligible = [agent for agent in eligible if agent["agent_id"] == agent_id]
        if not eligible:
            raise GovernanceError("no eligible agent is available")
        eligible.sort(key=lambda agent: (self._active_count(agent["agent_id"]), agent["agent_id"]))
        chosen = eligible[0]
        task["assigned_agent"] = chosen["agent_id"]
        task["status"] = "assigned"
        self._record("task_assigned", {
            "task_id": task_id, "agent_id": chosen["agent_id"], "role": chosen["role"],
        })
        return deepcopy(task)

    def release_failed_assignment(
        self, task_id: str, agent_id: str, reason: str
    ) -> Dict[str, Any]:
        """Release a failed worker assignment for an explicit host-controlled retry."""
        task = self._task(task_id)
        if task["status"] != "assigned" or task["assigned_agent"] != agent_id:
            raise GovernanceError("only the currently assigned worker can be released")
        if not isinstance(reason, str) or not reason.strip():
            raise GovernanceError("failure reason is required")
        task["status"] = "queued"
        task["assigned_agent"] = None
        task["result"] = None
        task["reviewer"] = None
        task["review"] = None
        task["reviews"] = []
        task["execution_attempts"] = task.get("execution_attempts", 0) + 1
        self._record("failed_assignment_released", {
            "task_id": task_id, "agent_id": agent_id,
            "attempt": task["execution_attempts"], "reason": reason[:500],
        })
        return deepcopy(task)

    def submit_result(
        self,
        task_id: str,
        agent_id: str,
        summary: str,
        evidence_refs: Sequence[str],
        changed_paths: Sequence[str] = (),
        test_status: str = "not_run",
        evidence_verification: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "assigned" or task["assigned_agent"] != agent_id:
            raise GovernanceError("only the assigned agent may submit a result")
        if not isinstance(summary, str) or not summary.strip():
            raise GovernanceError("a non-empty result summary is required")
        refs = self._normalize_strings(evidence_refs, "evidence_refs", required=True)
        paths = self._normalize_strings(changed_paths, "changed_paths", required=False)
        if test_status not in ("not_run", "passed", "failed", "blocked"):
            raise GovernanceError("invalid test_status")
        task["result"] = {
            "summary": summary,
            "evidence_refs": refs,
            "changed_paths": paths,
            "test_status": test_status,
            "evidence_verification": (
                deepcopy(dict(evidence_verification))
                if evidence_verification is not None else None
            ),
        }
        overlaps = []
        for other_id, other in self._tasks.items():
            if other_id == task_id or other["status"] not in self.ACTIVE_STATUSES or not other["result"]:
                continue
            shared = sorted(set(paths).intersection(other["result"]["changed_paths"]))
            if shared:
                overlaps.append({"task_id": other_id, "paths": shared})
                other["status"] = "conflict"
        if overlaps:
            task["status"] = "conflict"
            for overlap in overlaps:
                self._conflicts.append({
                    "task_a": task_id, "task_b": overlap["task_id"],
                    "paths": ",".join(overlap["paths"]), "status": "unresolved",
                })
            self._record("path_conflict_detected", {
                "task_id": task_id, "overlaps": overlaps,
            })
        else:
            task["status"] = "review_required"
        self._record("result_submitted", {
            "task_id": task_id, "agent_id": agent_id, "evidence_refs": refs,
            "changed_paths": paths, "test_status": test_status,
            "evidence_verified": bool(
                evidence_verification and evidence_verification.get("verified") is True
            ),
            "status": task["status"],
        })
        return deepcopy(task)

    def review_result(
        self,
        task_id: str,
        reviewer_id: str,
        verdict: str,
        reasons: Sequence[str],
    ) -> Dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "review_required":
            raise GovernanceError("task must be conflict-free and awaiting independent review")
        reviewer = self._agents.get(reviewer_id)
        if reviewer is None or "independent_review" not in reviewer["capabilities"]:
            raise GovernanceError("reviewer lacks independent_review capability")
        if reviewer_id == task["assigned_agent"]:
            raise GovernanceError("an agent cannot independently review its own work")
        required_roles = {
            "low": ("independent_reviewer",),
            "medium": ("independent_reviewer",),
            "high": ("independent_reviewer", "evidence_auditor"),
            "critical": ("independent_reviewer", "evidence_auditor", "security_reviewer"),
        }[task["risk"]]
        if reviewer["role"] not in required_roles:
            raise GovernanceError(
                "reviewer role %s is not required or authorized for %s-risk review"
                % (reviewer["role"], task["risk"])
            )
        if any(item["reviewer"] == reviewer_id for item in task["reviews"]):
            raise GovernanceError("a reviewer may submit only one review per task")
        if any(item["reviewer_role"] == reviewer["role"] for item in task["reviews"]):
            raise GovernanceError("each required review domain may be represented only once")
        if verdict not in ("accept", "reject", "request_changes"):
            raise GovernanceError("verdict must be accept, reject, or request_changes")
        reason_list = self._normalize_strings(reasons, "review reasons", required=True)
        if verdict == "accept" and task["result"]["changed_paths"] and task["result"]["test_status"] != "passed":
            raise GovernanceError("code-changing results require a passed test status before acceptance")
        if task["result"]["test_status"] == "failed" and verdict == "accept":
            raise GovernanceError("failed tests cannot receive an acceptance verdict")

        review = {
            "reviewer": reviewer_id,
            "reviewer_role": reviewer["role"],
            "verdict": verdict,
            "reasons": reason_list,
        }
        task["reviews"].append(review)
        task["reviewer"] = reviewer_id
        task["review"] = deepcopy(review)
        if verdict == "reject":
            task["status"] = "rejected"
        elif verdict == "request_changes":
            task["status"] = "changes_requested"
        else:
            completed_roles = {item["reviewer_role"] for item in task["reviews"]}
            task["status"] = (
                "accepted" if set(required_roles).issubset(completed_roles)
                else "review_required"
            )
        self._record("independent_review_completed", {
            "task_id": task_id, "reviewer_id": reviewer_id,
            "reviewer_role": reviewer["role"], "risk": task["risk"],
            "required_review_roles": list(required_roles),
            "verdict": verdict, "reasons": reason_list,
            "status": task["status"],
        })
        return deepcopy(task)

    def resolve_conflict(
        self,
        task_a: str,
        task_b: str,
        host_actor: str,
        keep_task_id: str,
    ) -> Dict[str, Any]:
        """Resolve an explicit path collision using a host decision, never a vote."""
        first = self._task(task_a)
        second = self._task(task_b)
        self._require_host_authority(host_actor, "resolve_conflict")
        if keep_task_id not in (task_a, task_b):
            raise GovernanceError("keep_task_id must identify one side of the conflict")
        pair = None
        for conflict in self._conflicts:
            if conflict["status"] == "unresolved" and {
                conflict["task_a"], conflict["task_b"]
            } == {task_a, task_b}:
                pair = conflict
                break
        if pair is None or first["status"] != "conflict" or second["status"] != "conflict":
            raise GovernanceError("no matching unresolved conflict exists")
        discard_id = task_b if keep_task_id == task_a else task_a
        keep = self._task(keep_task_id)
        discard = self._task(discard_id)
        pair["status"] = "resolved_by_host"
        pair["resolution"] = "keep:" + keep_task_id
        keep["status"] = "review_required"
        discard["status"] = "changes_requested"
        self._record("path_conflict_resolved_by_host", {
            "task_a": task_a, "task_b": task_b,
            "keep_task_id": keep_task_id, "discard_task_id": discard_id,
            "host_actor": host_actor,
        })
        return {
            "kept_task": deepcopy(keep),
            "changes_requested_task": deepcopy(discard),
            "resolution": "host_selected_winner",
        }

    def requeue_task(self, task_id: str, host_actor: str) -> Dict[str, Any]:
        """Return a changes-requested task to the queue after host authorization."""
        task = self._task(task_id)
        if task["status"] != "changes_requested":
            raise GovernanceError("only changes-requested tasks can be requeued")
        self._require_host_authority(host_actor, "requeue_task")
        task["status"] = "queued"
        task["assigned_agent"] = None
        task["reviewer"] = None
        task["result"] = None
        task["review"] = None
        task["reviews"] = []
        self._record("task_requeued_by_host", {
            "task_id": task_id, "host_actor": host_actor,
        })
        return deepcopy(task)

    def authorize_merge(self, task_id: str, host_actor: str, approved: bool) -> Dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "accepted":
            raise GovernanceError("only independently accepted tasks can request merge authorization")
        self._require_host_authority(host_actor, "authorize_merge")
        if approved is not True:
            raise GovernanceError("host approval is required; agents cannot authorize merges")
        task["status"] = "merge_authorized"
        task["merge_authorized_by"] = host_actor
        self._record("merge_authorized_by_host", {"task_id": task_id, "host_actor": host_actor})
        return deepcopy(task)

    def record_merge(self, task_id: str, host_actor: str, merged: bool) -> Dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "merge_authorized":
            raise GovernanceError("merge must be host-authorized before its outcome is recorded")
        self._require_host_authority(host_actor, "record_merge")
        if merged is not True and merged is not False:
            raise GovernanceError("merged must be a boolean")
        task["status"] = "merged" if merged else "merge_failed"
        task["merged_by"] = host_actor if merged else None
        self._record("host_merge_outcome", {
            "task_id": task_id, "host_actor": host_actor,
            "outcome": task["status"],
        })
        return deepcopy(task)

    def _require_host_authority(self, host_actor: str, action: str) -> None:
        if not isinstance(host_actor, str) or not host_actor.strip():
            raise GovernanceError("a host actor identity is required")
        if self._host_authorizer is None:
            raise GovernanceError("host authorization callback is not configured")
        if self._host_authorizer(host_actor, action) is not True:
            raise GovernanceError("host authorization denied")

    @property
    def agents(self) -> Dict[str, Dict[str, Any]]:
        """Return a defensive copy; workers must not mutate the host roster."""
        return deepcopy(self._agents)

    @property
    def tasks(self) -> Dict[str, Dict[str, Any]]:
        """Return a defensive copy of task state."""
        return deepcopy(self._tasks)

    @property
    def conflicts(self) -> List[Dict[str, str]]:
        """Return a defensive copy of conflict state."""
        return deepcopy(self._conflicts)

    @staticmethod
    def _normalize_strings(values: Sequence[str], label: str, required: bool) -> List[str]:
        if values is None or isinstance(values, (str, bytes)):
            raise GovernanceError("%s must be a sequence of strings" % label)
        try:
            items = list(values)
        except TypeError:
            raise GovernanceError("%s must be a sequence of strings" % label)
        if required and not items:
            raise GovernanceError("%s must not be empty" % label)
        if any(not isinstance(item, str) or not item.strip() for item in items):
            raise GovernanceError("%s must contain only non-empty strings" % label)
        return sorted(set(items))

    def _task(self, task_id: str) -> Dict[str, Any]:
        try:
            return self._tasks[task_id]
        except KeyError:
            raise GovernanceError("unknown task_id")

    def _active_count(self, agent_id: str) -> int:
        return sum(
            1 for task in self._tasks.values()
            if task["assigned_agent"] == agent_id and task["status"] in self.ACTIVE_STATUSES
        )

    def _record(self, event_type: str, payload: Dict[str, Any]) -> None:
        body = {
            "sequence": len(self._events) + 1,
            "event": event_type,
            "payload": deepcopy(payload),
            "previous_hash": self._head_hash,
        }
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        body["event_hash"] = digest
        self._events.append(body)
        self._head_hash = digest


    def export_state(self) -> Dict[str, Any]:
        """Return a JSON-safe snapshot of governance state, including its audit chain."""
        return {
            "schema_version": 1,
            "max_agents": self.max_agents,
            "max_active_tasks_per_agent": self.max_active_tasks_per_agent,
            "agents": deepcopy(self._agents),
            "tasks": deepcopy(self._tasks),
            "conflicts": deepcopy(self._conflicts),
            "events": deepcopy(self._events),
            "head_hash": self._head_hash,
        }

    @classmethod
    def from_state(
        cls,
        state: Dict[str, Any],
        host_authorizer: Optional[Callable[[str, str], bool]] = None,
    ) -> "MultiAgentGovernance":
        """Restore a validated snapshot; host authority is injected, never persisted."""
        if not isinstance(state, dict) or state.get("schema_version") != 1:
            raise GovernanceError("unsupported or malformed governance snapshot")
        max_agents = state.get("max_agents")
        active_limit = state.get("max_active_tasks_per_agent")
        agents = state.get("agents")
        tasks = state.get("tasks")
        conflicts = state.get("conflicts")
        events = state.get("events")
        head_hash = state.get("head_hash")
        if isinstance(max_agents, bool) or not isinstance(max_agents, int) or not 1 <= max_agents <= 100:
            raise GovernanceError("invalid max_agents in governance snapshot")
        if isinstance(active_limit, bool) or not isinstance(active_limit, int) or active_limit < 1:
            raise GovernanceError("invalid active-task limit in governance snapshot")
        if not isinstance(agents, dict) or not 1 <= len(agents) <= max_agents:
            raise GovernanceError("invalid agent roster in governance snapshot")
        if not isinstance(tasks, dict) or not isinstance(conflicts, list) or not isinstance(events, list):
            raise GovernanceError("invalid task, conflict, or event collection in governance snapshot")
        if not isinstance(head_hash, str) or len(head_hash) != 64:
            raise GovernanceError("invalid governance audit head")
        valid_roles = {role.key for role in ROLE_CATALOG}
        for agent_id, agent in agents.items():
            if (not isinstance(agent_id, str) or not isinstance(agent, dict)
                    or agent.get("agent_id") != agent_id or agent.get("role") not in valid_roles
                    or not isinstance(agent.get("capabilities"), list)
                    or any(not isinstance(item, str) or not item for item in agent["capabilities"])):
                raise GovernanceError("invalid agent entry in governance snapshot")
        for task_id, task in tasks.items():
            if (not isinstance(task_id, str) or not isinstance(task, dict)
                    or task.get("task_id") != task_id or task.get("status") not in cls.TASK_STATUSES
                    or task.get("risk") not in ("low", "medium", "high", "critical")):
                raise GovernanceError("invalid task entry in governance snapshot")
            assigned = task.get("assigned_agent")
            if assigned is not None and assigned not in agents:
                raise GovernanceError("task references an unknown assigned agent")
        restored = cls.__new__(cls)
        restored.max_agents = max_agents
        restored.max_active_tasks_per_agent = active_limit
        restored._host_authorizer = host_authorizer
        restored._agents = deepcopy(agents)
        restored._tasks = deepcopy(tasks)
        restored._conflicts = deepcopy(conflicts)
        restored._events = deepcopy(events)
        restored._head_hash = head_hash
        if not restored.audit()["integrity_valid"]:
            raise GovernanceError("governance snapshot audit chain failed verification")
        return restored

    def audit(self) -> Dict[str, Any]:
        previous = "0" * 64
        valid = True
        for expected_sequence, event in enumerate(self._events, 1):
            body = {
                "sequence": event["sequence"],
                "event": event["event"],
                "payload": event["payload"],
                "previous_hash": event["previous_hash"],
            }
            encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            expected_hash = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
            if (
                event["sequence"] != expected_sequence
                or event["previous_hash"] != previous
                or event["event_hash"] != expected_hash
            ):
                valid = False
                break
            previous = event["event_hash"]
        valid = valid and previous == self._head_hash
        return {
            "event_count": len(self._events),
            "integrity_valid": valid,
            "head_hash": self._head_hash,
            "mode": "in_memory_hash_chain",
            "persistent": False,
            "independent_checkpoint": False,
        }

    def events(self) -> List[Dict[str, Any]]:
        return deepcopy(self._events)

