"""Create-only work checkpoints and PR binding snapshots for resumable work."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .path_safety import path_has_symlink


class CheckpointError(ValueError):
    pass


SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
REF_INVALID = set("\x00\r\n ~^:?*[\\")
STAGES = {"base", "branch", "bind", "recover", "pr", "adoption", "verification", "audit", "readiness"}


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise CheckpointError(f"{label} must be non-empty text")
    return value.strip()


def _digest(value: Any, label: str, pattern: re.Pattern[str] = SHA256) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise CheckpointError(f"{label} has an invalid digest")
    return value


def _reject_symlink_path(path: Path, label: str) -> None:
    if path_has_symlink(path):
        raise CheckpointError(f"{label} must not traverse a symbolic link")


def validate_ref(value: Any) -> str:
    ref = _text(value, "Git branch ref")
    if (len(ref) > 255 or ref.startswith(("-", "/")) or ref.endswith(("/", ".")) or "//" in ref
            or ".." in ref or "@{" in ref or any(char in REF_INVALID for char in ref)
            or any(part.startswith(".") or part.endswith(".lock") for part in ref.split("/"))):
        raise CheckpointError("Git branch ref is invalid")
    return ref


@dataclass(frozen=True)
class InitialPRBaseProof:
    """The first observed advanced base, bound to the originating work identity."""

    execution_binding_sha256: str
    initial_head_sha40: str
    current_base_sha40: str

    def validate(self) -> "InitialPRBaseProof":
        _digest(self.execution_binding_sha256, "initial PR execution binding")
        _digest(self.initial_head_sha40, "initial PR HEAD", SHA40)
        _digest(self.current_base_sha40, "initial PR base", SHA40)
        return self

    def payload(self) -> dict[str, str]:
        self.validate()
        return {"execution_binding_sha256": self.execution_binding_sha256,
                "initial_head_sha40": self.initial_head_sha40,
                "current_base_sha40": self.current_base_sha40}

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.payload())).hexdigest()


@dataclass(frozen=True)
class PRBinding:
    repository: str
    issue_number: int
    adc_comment_id: int
    adc_sha256: str
    base_sha40: str
    branch_ref: str
    pr_number: int
    pr_head_sha40: str
    current_base_sha40: str | None = None
    current_base_advance_sha256: str | None = None
    adoption_id: str | None = None
    execution_epoch_sha256: str | None = None
    main_integration_sha256: str | None = None
    main_integration_comment_id: int | None = None
    initial_base_proof: InitialPRBaseProof | None = None

    def validate(self) -> "PRBinding":
        if not isinstance(self.repository, str) or not REPOSITORY.fullmatch(self.repository):
            raise CheckpointError("PRBinding repository must be owner/name")
        for value, label in (
            (self.issue_number, "PRBinding Issue number"),
            (self.adc_comment_id, "PRBinding ADC Comment ID"),
            (self.pr_number, "PRBinding PR number"),
        ):
            if type(value) is not int or value < 1:
                raise CheckpointError(f"{label} must be positive")
        _digest(self.adc_sha256, "PRBinding ADC SHA-256")
        _digest(self.base_sha40, "PRBinding base SHA", SHA40)
        _digest(self.pr_head_sha40, "PRBinding PR HEAD", SHA40)
        if self.initial_base_proof is not None:
            if (not isinstance(self.initial_base_proof, InitialPRBaseProof)
                    or self.initial_base_proof.validate().current_base_sha40 != self.current_base_sha40
                    or self.current_base_advance_sha256 is not None or self.main_integration_sha256 is not None
                    or self.main_integration_comment_id is not None or self.adoption_id is not None
                    or self.execution_epoch_sha256 is not None):
                raise CheckpointError("initial PR base proof conflicts with other binding fields")
        if self.current_base_sha40 is None:
            if (self.current_base_advance_sha256 is not None or self.main_integration_sha256 is not None
                    or self.main_integration_comment_id is not None):
                raise CheckpointError("PRBinding current-base proof fields require an effective base SHA")
        elif self.initial_base_proof is None and ((self.current_base_advance_sha256 is None) == (self.main_integration_sha256 is None)):
            raise CheckpointError("PRBinding current-base SHA requires exactly one typed proof")
        if self.current_base_sha40 is not None:
            _digest(self.current_base_sha40, "PRBinding current base SHA", SHA40)
            if self.current_base_sha40 == self.base_sha40:
                raise CheckpointError("PRBinding current base must differ from the frozen base")
            if self.current_base_advance_sha256 is not None:
                _digest(self.current_base_advance_sha256, "PRBinding current-base evidence SHA-256")
            if self.main_integration_sha256 is not None:
                _digest(self.main_integration_sha256, "PRBinding main-integration evidence SHA-256")
            if self.main_integration_comment_id is not None:
                if type(self.main_integration_comment_id) is not int or self.main_integration_comment_id < 1:
                    raise CheckpointError("PRBinding main-integration evidence Comment ID must be positive")
        if self.adoption_id is not None:
            _digest(self.adoption_id, "PRBinding adoption ID")
        if self.execution_epoch_sha256 is not None:
            _digest(self.execution_epoch_sha256, "PRBinding Issue execution epoch")
            if (self.adoption_id is not None or self.current_base_advance_sha256 is not None
                    or (self.current_base_sha40 is not None and self.main_integration_sha256 is None)):
                raise CheckpointError("execution epoch and adoption/base-advance proofs are mutually exclusive")
        if self.main_integration_sha256 is not None and (
                self.execution_epoch_sha256 is None or self.adoption_id is not None
                or self.current_base_advance_sha256 is not None):
            raise CheckpointError("main-integration proof requires an execution-epoch PRBinding")
        validate_ref(self.branch_ref)
        return self

    def payload(self) -> dict[str, Any]:
        self.validate()
        value = {
            "adc_comment_id": self.adc_comment_id,
            "adc_sha256": self.adc_sha256,
            "base_sha40": self.base_sha40,
            "branch_ref": self.branch_ref,
            "issue_number": self.issue_number,
            "pr_head_sha40": self.pr_head_sha40,
            "pr_number": self.pr_number,
            "repository": self.repository,
            "schema": ("PASES_PR_BINDING_V7" if self.initial_base_proof is not None else
                       "PASES_PR_BINDING_V6" if self.main_integration_comment_id is not None else
                       "PASES_PR_BINDING_V5" if self.main_integration_sha256 is not None else
                       "PASES_PR_BINDING_V4" if self.execution_epoch_sha256 is not None else
                       "PASES_PR_BINDING_V3" if self.adoption_id is not None else
                       "PASES_PR_BINDING_V1" if self.current_base_sha40 is None else "PASES_PR_BINDING_V2"),
        }
        if self.execution_epoch_sha256 is not None:
            value["execution_epoch_sha256"] = self.execution_epoch_sha256
        if self.adoption_id is not None:
            value["adoption_id"] = self.adoption_id
        if self.current_base_sha40 is not None:
            value["current_base_sha40"] = self.current_base_sha40
            if self.initial_base_proof is not None:
                value["initial_base_proof"] = self.initial_base_proof.payload()
            elif self.main_integration_sha256 is not None:
                value["main_integration_sha256"] = self.main_integration_sha256
                if self.main_integration_comment_id is not None:
                    value["main_integration_comment_id"] = self.main_integration_comment_id
            else:
                value["current_base_advance_sha256"] = self.current_base_advance_sha256
        return value

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.payload())).hexdigest()

    def to_bytes(self) -> bytes:
        value = self.payload()
        value["pr_binding_sha256"] = self.sha256
        return _canonical(value) + b"\n"


@dataclass(frozen=True)
class WorkCheckpoint:
    execution_binding_sha256: str | None
    current_head_sha40: str
    worktree_clean: bool
    completed_stage: str
    artifact_digests: tuple[tuple[str, str], ...]
    step: int
    execution_adoption_sha256: str | None = None
    execution_epoch_sha256: str | None = None

    def validate(self) -> "WorkCheckpoint":
        identities = sum(item is not None for item in (
            self.execution_binding_sha256, self.execution_adoption_sha256, self.execution_epoch_sha256,
        ))
        if identities != 1:
            raise CheckpointError("Checkpoint must bind exactly one execution identity")
        if self.execution_adoption_sha256 is None and self.execution_epoch_sha256 is None:
            _digest(self.execution_binding_sha256, "Checkpoint ExecutionBinding digest")
        elif self.execution_binding_sha256 is not None or (self.execution_adoption_sha256 is not None
                                                           and self.execution_epoch_sha256 is not None):
            raise CheckpointError("Checkpoint cannot bind both a normal ExecutionBinding and an adopted epoch")
        elif self.execution_adoption_sha256 is not None:
            _digest(self.execution_adoption_sha256, "Checkpoint adopted epoch digest")
        else:
            _digest(self.execution_epoch_sha256, "Checkpoint Issue execution epoch digest")
        _digest(self.current_head_sha40, "Checkpoint current HEAD", SHA40)
        if type(self.worktree_clean) is not bool:
            raise CheckpointError("Checkpoint worktree_clean must be boolean")
        if not isinstance(self.completed_stage, str) or self.completed_stage not in STAGES:
            raise CheckpointError("Checkpoint completed_stage is unknown")
        if type(self.step) is not int or self.step < 1:
            raise CheckpointError("Checkpoint step must be positive")
        if type(self.artifact_digests) is not tuple:
            raise CheckpointError("Checkpoint artifact_digests must be a tuple")
        names: list[str] = []
        for item in self.artifact_digests:
            if type(item) is not tuple or len(item) != 2:
                raise CheckpointError("Checkpoint artifact digest entries must be (name, sha256)")
            name, digest = item
            names.append(_text(name, "Checkpoint artifact name"))
            _digest(digest, f"Checkpoint artifact digest for {name}")
        if names != sorted(names) or len(names) != len(set(names)):
            raise CheckpointError("Checkpoint artifact digests must have sorted unique names")
        return self

    def payload(self) -> dict[str, Any]:
        self.validate()
        value = {
            "artifact_digests": [{"name": name, "sha256": digest} for name, digest in self.artifact_digests],
            "completed_stage": self.completed_stage,
            "current_head_sha40": self.current_head_sha40,
            "schema": ("PASES_WORK_CHECKPOINT_V3" if self.execution_epoch_sha256 is not None else
                       "PASES_WORK_CHECKPOINT_V2" if self.execution_adoption_sha256 is not None else
                       "PASES_WORK_CHECKPOINT_V1"),
            "step": self.step,
            "worktree_clean": self.worktree_clean,
        }
        if self.execution_adoption_sha256 is None and self.execution_epoch_sha256 is None:
            value["execution_binding_sha256"] = self.execution_binding_sha256
        elif self.execution_adoption_sha256 is not None:
            value["execution_adoption_sha256"] = self.execution_adoption_sha256
        else:
            value["execution_epoch_sha256"] = self.execution_epoch_sha256
        return value

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.payload())).hexdigest()

    def to_bytes(self) -> bytes:
        value = self.payload()
        value["checkpoint_sha256"] = self.sha256
        return _canonical(value) + b"\n"


def checkpoint_path(work_directory: Path, issue_number: int, step: int) -> Path:
    if type(issue_number) is not int or issue_number < 1 or type(step) is not int or step < 1:
        raise CheckpointError("Checkpoint Issue and step must be positive integers")
    root = Path(work_directory)
    if not root.is_absolute():
        raise CheckpointError("Checkpoint work directory must be absolute")
    return root / ".p_ases" / "state" / str(issue_number) / f"checkpoint-{step:06d}.json"


def read_pr_binding(path: Path) -> PRBinding:
    location = Path(path)
    _reject_symlink_path(location, "PRBinding path")
    try:
        raw = location.read_bytes()
        value = json.loads(raw.decode("utf-8", errors="strict"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CheckpointError("PRBinding is missing or invalid JSON") from exc
    common = {
        "adc_comment_id", "adc_sha256", "base_sha40", "branch_ref", "issue_number",
        "pr_binding_sha256", "pr_head_sha40", "pr_number", "repository", "schema",
    }
    schema = value.get("schema") if isinstance(value, dict) else None
    expected = (common | {"current_base_sha40", "initial_base_proof"}
                if schema == "PASES_PR_BINDING_V7" else
                common if schema == "PASES_PR_BINDING_V1" else
                common | {"current_base_advance_sha256", "current_base_sha40"}
                if schema == "PASES_PR_BINDING_V2" else
                common | {"adoption_id"}
                if schema == "PASES_PR_BINDING_V3" and "current_base_sha40" not in value else
                common | {"adoption_id", "current_base_advance_sha256", "current_base_sha40"}
                if schema == "PASES_PR_BINDING_V3" and "current_base_sha40" in value else
                common | {"current_base_sha40", "execution_epoch_sha256", "main_integration_sha256",
                          "main_integration_comment_id"}
                if schema == "PASES_PR_BINDING_V6" else
                common | {"current_base_sha40", "execution_epoch_sha256", "main_integration_sha256"}
                if schema == "PASES_PR_BINDING_V5" else
                common | {"execution_epoch_sha256"} if schema == "PASES_PR_BINDING_V4" else set())
    if not isinstance(value, dict) or set(value) != expected:
        raise CheckpointError("PRBinding has unknown/missing fields or schema")
    proof = value.get("initial_base_proof")
    if proof is not None:
        if not isinstance(proof, dict) or set(proof) != {
                "execution_binding_sha256", "initial_head_sha40", "current_base_sha40"}:
            raise CheckpointError("initial PR base proof has unknown or missing fields")
        proof = InitialPRBaseProof(**proof).validate()
    binding = PRBinding(
        repository=value["repository"], issue_number=value["issue_number"],
        adc_comment_id=value["adc_comment_id"], adc_sha256=value["adc_sha256"],
        base_sha40=value["base_sha40"], branch_ref=value["branch_ref"],
        pr_number=value["pr_number"], pr_head_sha40=value["pr_head_sha40"],
        current_base_sha40=value.get("current_base_sha40"),
        current_base_advance_sha256=value.get("current_base_advance_sha256"),
        adoption_id=value.get("adoption_id"),
        execution_epoch_sha256=value.get("execution_epoch_sha256"),
        main_integration_sha256=value.get("main_integration_sha256"),
        main_integration_comment_id=value.get("main_integration_comment_id"),
        initial_base_proof=proof,
    ).validate()
    if value["pr_binding_sha256"] != binding.sha256 or binding.to_bytes() != raw:
        raise CheckpointError("PRBinding digest or canonical byte representation does not match")
    return binding


def write_pr_binding(path: Path, binding: PRBinding) -> str:
    """Create the PRBinding once; conflicting retries never replace it."""
    binding.validate()
    destination = Path(path)
    _reject_symlink_path(destination, "PRBinding path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    _reject_symlink_path(destination, "PRBinding path")
    data = binding.to_bytes()
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent)
    temporary = Path(temporary_name)
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, destination)
        except FileExistsError:
            if destination.is_symlink() or destination.read_bytes() != data:
                raise CheckpointError("PRBinding already exists with different bytes")
        finally:
            temporary.unlink(missing_ok=True)
    except OSError as exc:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise CheckpointError("Could not atomically store PRBinding") from exc
    if read_pr_binding(destination) != binding:
        raise CheckpointError("PRBinding readback changed")
    return binding.sha256


def read_checkpoint(path: Path) -> WorkCheckpoint:
    location = Path(path)
    _reject_symlink_path(location, "Checkpoint path")
    try:
        raw = location.read_bytes()
        value = json.loads(raw.decode("utf-8", errors="strict"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CheckpointError("Checkpoint is missing or invalid JSON") from exc
    common = {
        "artifact_digests", "checkpoint_sha256", "completed_stage", "current_head_sha40",
        "schema", "step", "worktree_clean",
    }
    schema = value.get("schema") if isinstance(value, dict) else None
    expected = (common | {"execution_binding_sha256"} if schema == "PASES_WORK_CHECKPOINT_V1" else
                common | {"execution_adoption_sha256"} if schema == "PASES_WORK_CHECKPOINT_V2" else
                common | {"execution_epoch_sha256"} if schema == "PASES_WORK_CHECKPOINT_V3" else set())
    if not isinstance(value, dict) or set(value) != expected:
        raise CheckpointError("Checkpoint has unknown/missing fields or schema")
    if not isinstance(value["artifact_digests"], list):
        raise CheckpointError("Checkpoint artifact_digests must be an array")
    artifacts = []
    for item in value["artifact_digests"]:
        if not isinstance(item, dict) or set(item) != {"name", "sha256"}:
            raise CheckpointError("Checkpoint artifact digest has unknown/missing fields")
        artifacts.append((item["name"], item["sha256"]))
    checkpoint = WorkCheckpoint(
        execution_binding_sha256=value.get("execution_binding_sha256"),
        current_head_sha40=value["current_head_sha40"], worktree_clean=value["worktree_clean"],
        completed_stage=value["completed_stage"], artifact_digests=tuple(artifacts), step=value["step"],
        execution_adoption_sha256=value.get("execution_adoption_sha256"),
        execution_epoch_sha256=value.get("execution_epoch_sha256"),
    ).validate()
    if value["checkpoint_sha256"] != checkpoint.sha256 or checkpoint.to_bytes() != raw:
        raise CheckpointError("Checkpoint digest or canonical bytes do not match")
    return checkpoint


def write_checkpoint(path: Path, checkpoint: WorkCheckpoint) -> str:
    """Persist one immutable step; identical retries reuse it, changed bytes conflict."""
    checkpoint.validate()
    destination = Path(path)
    _reject_symlink_path(destination, "Checkpoint path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    _reject_symlink_path(destination, "Checkpoint path")
    data = checkpoint.to_bytes()
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent)
    temporary = Path(temporary_name)
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, destination)
        except FileExistsError:
            if destination.is_symlink() or destination.read_bytes() != data:
                raise CheckpointError("Checkpoint step already exists with different bytes")
        finally:
            temporary.unlink(missing_ok=True)
    except OSError as exc:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise CheckpointError("Could not atomically store Checkpoint") from exc
    if read_checkpoint(destination) != checkpoint:
        raise CheckpointError("Checkpoint readback changed")
    return checkpoint.sha256
