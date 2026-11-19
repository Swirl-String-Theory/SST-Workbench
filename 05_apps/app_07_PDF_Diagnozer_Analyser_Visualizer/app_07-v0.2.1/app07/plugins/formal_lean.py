"""SST Formal Verification manifest -> app_07 v1 research report contract.

REPORT ONLY: never executes Lean, never promotes an SST physics claim.
Local file hashes attest bytes; local Git objects attest source identity;
neither independently attests a user's stated Lean execution.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import re
import subprocess

from ..api import canonical_json, validate_contract, ContractError

ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
PASS_WORDS = {"PASS_LOCAL_LEAN", "PASS_LOCAL_LEAN_USER_REPORTED"}
STAGE_STATUS = {"PASS_LOCAL_LEAN", "PASS_LOCAL_LEAN_USER_REPORTED", "FAIL", "NOT_EXECUTED", "BLOCKED", "UNRESOLVED"}
SHA = re.compile(r"^[0-9a-fA-F]{7,40}$")


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(repo: Path, *args: str) -> str | None:
    if not repo.is_dir() or not (repo / ".git").exists():
        return None
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=15,
                           check=False)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def _source_path(repo: Path, base: Path, candidate: str | None) -> Path | None:
    if not candidate:
        return None
    p = Path(candidate).expanduser()
    if p.is_absolute():
        return p
    # Repo root is authoritative for paths embedded in local manifests.
    if repo.is_dir() and (repo / p).is_file():
        return repo / p
    return base / p


def _source_evidence(evidence: list, eid: str, kind: str, candidate: str | None,
                     repo: Path, base: Path, note: str) -> str:
    p = _source_path(repo, base, candidate)
    exists = bool(p and p.is_file())
    evidence.append({"id":eid, "kind":kind, "origin":str(p) if p else (candidate or "NOT_SUPPLIED"),
                     "sha256":_hash(p) if exists else None,
                     "verification":"VERIFIED_LOCAL_SHA256" if exists else "MISSING",
                     "note":note + (" SHA-256 authenticates the file bytes, not the Lean execution."
                                   if exists else " File unavailable at report generation.")})
    return eid


def build_contract(manifest_path: str | Path, output_path: str | Path) -> Path:
    src = Path(manifest_path).expanduser().resolve()
    if not src.is_file():
        raise ContractError("FORMAL_MANIFEST_NOT_FOUND: " + str(src))
    try:
        manifest = json.loads(src.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ContractError("FORMAL_MANIFEST_INVALID_JSON") from exc
    if manifest.get("schema") != "SST-FORMAL-REPORT-INPUT-1":
        raise ContractError("FORMAL_MANIFEST_SCHEMA_MISMATCH")
    stages = manifest.get("stages")
    if not isinstance(stages, list) or not stages:
        raise ContractError("FORMAL_STAGES_REQUIRED")
    ids = [x.get("id") for x in stages]
    if any(not isinstance(x, str) or not re.fullmatch(r"FV[0-9]+[A-Z0-9-]*", x) for x in ids):
        raise ContractError("FORMAL_STAGE_ID_INVALID")
    if len(ids) != len(set(ids)):
        raise ContractError("DUPLICATE_FORMAL_STAGES")

    repo_text = manifest.get("repo_path") or ""
    repo = Path(repo_text).expanduser() if repo_text else Path("__repo_not_supplied__")
    base = src.parent
    evidence = [{"id":"manifest", "kind":"source_reported_formal_history", "origin":str(src),
                 "sha256":_hash(src), "verification":"VERIFIED_LOCAL_SHA256",
                 "note":"The file bytes are hash-verified. Claims about local Lean builds are source-attested, not independently rerun."}]
    runs=[]; gates=[]; fullstages=[]; metadata_warnings=[]; metadata_seen=0
    for stage in stages:
        sid=stage["id"]
        commit=stage.get("commit", "")
        if not SHA.fullmatch(commit):
            raise ContractError("FORMAL_INVALID_COMMIT: " + sid)
        state=stage.get("status")
        if state not in STAGE_STATUS:
            raise ContractError("FORMAL_INVALID_STATUS: " + sid)
        axioms=stage.get("axioms", [])
        if not isinstance(axioms,list) or any(not isinstance(a,str) for a in axioms):
            raise ContractError("FORMAL_INVALID_AXIOMS: " + sid)
        if len(axioms) != len(set(axioms)):
            raise ContractError("FORMAL_DUPLICATE_AXIOMS: " + sid)
        if state in PASS_WORDS and (set(axioms) - ALLOWED_AXIOMS):
            raise ContractError("FORMAL_PASS_HAS_UNAPPROVED_AXIOMS: " + sid)
        thms=stage.get("theorems", [])
        if not thms or any(not isinstance(t,str) or not t.startswith("SSTFormal.") for t in thms):
            raise ContractError("FORMAL_THEOREMS_REQUIRED: " + sid)
        if state in PASS_WORDS and stage.get("reported_exit_code") != 0:
            raise ContractError("FORMAL_PASS_REQUIRES_REPORTED_EXIT_0: " + sid)
        if state in PASS_WORDS and stage.get("no_sorryAx_reported") is not True:
            raise ContractError("FORMAL_PASS_REQUIRES_SORRY_AUDIT: " + sid)
        if state in PASS_WORDS and not set(axioms) == ALLOWED_AXIOMS:
            raise ContractError("FORMAL_PASS_REQUIRES_COMPLETE_AXIOM_AUDIT: " + sid)

        proof_eids=["manifest"]
        logref=_source_evidence(evidence, "log_"+sid, "lean_build_log",
                                stage.get("build_log"), repo, base,
                                "Source-reported Lean build output for stage " + sid + ".")
        if evidence[-1]["verification"] != "MISSING": proof_eids.append(logref)
        valref=_source_evidence(evidence, "validation_"+sid, "local_validation_record",
                                stage.get("validation_file"), repo, base,
                                "Locally supplied stage validation record for " + sid + ".")
        if evidence[-1]["verification"] != "MISSING":
            proof_eids.append(valref)
            vp = _source_path(repo, base, stage.get("validation_file"))
            try:
                vv = json.loads(vp.read_text(encoding="utf-8"))
                metadata_seen += 1
                if vv.get("execution",{}).get("independent_assistant_execution") is True:
                    metadata_warnings.append(sid + ": local validation JSON asserts independent_assistant_execution=true; reporter did not independently execute Lean")
                if vv.get("version") and str(vv["version"]) not in {str(stage.get("version")), str(stage.get("version")).lstrip("v"), str(stage.get("version"))+"-starter"}:
                    metadata_warnings.append(sid + ": local validation JSON version differs from stage manifest")
            except (UnicodeError, json.JSONDecodeError, OSError, TypeError):
                metadata_warnings.append(sid + ": local validation JSON unreadable or invalid")
        srcrefs=[]
        for i,source_file in enumerate(stage.get("source_files", [])):
            eid=_source_evidence(evidence, f"source_{sid}_{i}", "lean_source", source_file,
                                 repo, base, "Lean source for " + sid + ".")
            if evidence[-1]["verification"] != "MISSING": srcrefs.append(eid)

        git_commit = _git(repo, "rev-parse", "--verify", f"{commit}^{{commit}}")
        git_branch = _git(repo, "rev-parse", "--verify", stage.get("branch", "")) if stage.get("branch") else None
        git_branch_matches = bool(git_commit and git_branch and git_commit == git_branch)
        actual_commit_matches = bool(git_commit and git_commit.lower().startswith(commit.lower()))
        # A Git object can be checked without running or rerunning a proof.
        reported_pass = state in PASS_WORDS
        display = "PASS" if reported_pass else (state if state in {"FAIL","BLOCKED","NOT_EXECUTED","UNRESOLVED"} else "UNRESOLVED")
        note=("User/source-reported Lean exit=0, allowed axioms, no sorryAx; not rerun by report service. "
              if reported_pass else "Not a local Lean PASS. ")
        note+=("Git commit object matched; " if actual_commit_matches else "Git commit unverified; ")
        note+=("branch head matched. " if git_branch_matches else "branch head unverified/mismatched. ")
        if stage.get("remarks"):note+=str(stage["remarks"])
        runs.append({"id":sid, "backend":"Lean 4 local (user reported)", "status":display,
                     "evidence_refs":proof_eids,
                     "configuration":{"branch":stage.get("branch"),"commit":commit,
                       "build_script":stage.get("build_script"),"lean_toolchain":manifest.get("lean_toolchain"),
                       "source_files":stage.get("source_files",[]),
                       "git_object_match":actual_commit_matches,"branch_head_match":git_branch_matches},
                     "metrics":{"theorem_count":len(thms),"reported_exit_code":stage.get("reported_exit_code"),
                       "local_source_files_hashed":len(srcrefs),"locally_verified_build_log":logref in proof_eids,
                       "local_git_commit_match":actual_commit_matches},
                     "note":note})
        gates.append({"id":"PROOF_"+sid,"question":"Was the " + sid + " Lean proof accepted locally with the allowed axioms?",
                      "status":display, "evidence_refs":proof_eids if display=="PASS" else [],
                      "justification":note + " Proof accepted = correctness within formal statement assumptions only."})
        fullstages.append({"id":sid,"version":stage.get("version"),"branch":stage.get("branch"),
                           "commit":commit,"build_script":stage.get("build_script"),"build_log":stage.get("build_log"),
                           "validation_file":stage.get("validation_file"),"source_files":stage.get("source_files",[]),
                           "reported_status":state,"reported_exit_code":stage.get("reported_exit_code"),
                           "no_sorryAx_reported":stage.get("no_sorryAx_reported"),"axioms":axioms,
                           "theorems":thms,"assumptions":stage.get("assumptions",[]),
                           "goal":stage.get("goal", ""),"result":stage.get("result", ""),
                           "remarks":stage.get("remarks",""),
                           "git_object_match":actual_commit_matches,
                           "branch_head_match":git_branch_matches,
                           "source_evidence_ids":srcrefs})

    gates.extend([
      {"id":"PROVENANCE_METADATA","question":"Are supplied validation metadata records consistent with independent-execution claims?",
       "status":"FAIL" if metadata_warnings else ("PASS" if metadata_seen == len(stages) else "NOT_EXECUTED"),
       "evidence_refs":["manifest"] if (metadata_warnings or metadata_seen==len(stages)) else [],
       "justification":"; ".join(metadata_warnings) if metadata_warnings else
          ("All stage validation JSON files inspected for known contradictions." if metadata_seen==len(stages)
           else "Only %d of %d stage validation JSON files accessible; incomplete provenance review." % (metadata_seen,len(stages)))},
      {"id":"SOURCE_GIT_RECHECK","question":"Has the reporter verified each referenced Git commit and branch in the local repository?",
       "status":"PASS" if all(s["git_object_match"] and s["branch_head_match"] for s in fullstages) else "NOT_EXECUTED",
       "evidence_refs":["manifest"] if all(s["git_object_match"] and s["branch_head_match"] for s in fullstages) else [],
       "justification":"Git object identity verified locally; this is not a Lean rerun." if all(s["git_object_match"] and s["branch_head_match"] for s in fullstages) else "At least one expected commit/branch not verified from locally accessible Git data."},
      {"id":"INDEPENDENT_PROOF_RUN","question":"Was the SST extension independently rerun by the reporting service?",
       "status":"NOT_EXECUTED", "evidence_refs":[],
       "justification":"The PDF Visualizer is read-only; it does not execute Lean, nanoda, or Comparator."},
      {"id":"ACTIVE_SWIRL_CLOCK","question":"Is an active feedback mechanism derived and proved to stabilize the Euler dynamics?",
       "status":"NOT_EXECUTED", "evidence_refs":[],
       "justification":"The formal results treat passive time reparameterization. Active feedback is outside the proved model."},
    ])

    question=("Does an integrated strictly positive passive Swirl Clock remove the Euler C1 "
              "singularity at the finite endpoint of the unforced incompressible flow?")
    methods=[
      {"name":"Unforced incompressible Euler background", "description":
       "The source formalization supplies a finite-time blowup example. SST extensions do not change the flow equations.",
       "equations":[{"latex":r"\partial_t\mathbf{u}+(\mathbf{u}\cdot\nabla)\mathbf{u}=-\nabla P,\qquad\nabla\cdot\mathbf{u}=0",
                     "status":"STANDARD", "caption":"Euler evolution; no external forcing."}]},
      {"name":"Passive clock model", "description":
       "Stage B assumes continuous globally strictly positive dimensionless q; this is not an independently established SST constitutive law.",
       "equations":[{"latex":r"\tau(t)=\int_0^t q(s)\,ds,\qquad q(t)>0",
                      "status":"DEFINED", "caption":"Defines operational time; no additional force term."}]},
      {"name":"Endpoint blowup statement", "description":
       "FV02-C2 relates the actual Euler C1 norm and ENNReal Filter.limsup through the integrated clock, conditional on the formal premises.",
       "equations":[{"latex":r"\limsup_{t\uparrow T_*}\|\mathbf{u}(t)\|_{C^1}=\infty\ \Longrightarrow\ \limsup_{\tau\uparrow\tau_*}\|\mathbf{u}(t(\tau))\|_{C^1}=\infty",
                      "status":"DEFINED", "caption":"Proved only for passive time reparameterization and the imported Euler solution."}]}
    ]
    all_pass=all(s["reported_status"] in PASS_WORDS for s in fullstages)
    c={"contract_version":"1.0.0","report_id":str(manifest.get("report_id","SSTFormal-FV01-FV02")),
       "family":{"catalog_id":"SST-FORMAL","version":"v0.5.0","title":"SST Formal Verification: passive clock and Euler C1 endpoint",
                 "plugin":"sst_formal_lean","source_path":str(src)},
       "framework":{"name":"Lean / Mathlib / NavierStokesAndEuler fork",
          "version":str(manifest.get("lean_toolchain","UNKNOWN")),
          "verification_status":"SOURCE_ATTESTED_LOCAL_LEAN; NO INDEPENDENT REPORTER RERUN; formal claims conditional",
          "reporter_role":"RENDER_ONLY_NO_SCIENCE_PROMOTION","instance_id":None,"manifest_sha256":None},
       "research":{"question":question,
           "hypothesis":"Passive monotone time change cannot eliminate a singularity of the same Euler field.",
           "falsification_criterion":"A Lean type-check failure, unapproved axiom, hidden sorryAx, invalid clock assumptions, or invalid endpoint/actual-norm bridge invalidates the corresponding formal claim.",
           "scope":"Formal, conditional theorem verification only. No SST material-vortex stability, active feedback, numerical Euler, or empirical quantum prediction established."},
       "methods":methods,"evidence":evidence,"runs":runs,"gates":gates,
       "conclusion":{"scientific_status":"UNRESOLVED",
          "observed":("All five stages are reported as locally Lean-accepted with exit 0; " if all_pass else "Some stages are not reported as locally passing; ")+
          "source-provided axioms contain only propext, Classical.choice, and Quot.sound. No independent rerun performed here.",
          "unresolved":"Quantification of spatially varying clock fields, almost-everywhere positive rates, and any active Euler pressure-Hessian feedback remain unproved.",
          "next_experiment":"Formalize an explicit physically consistent active feedback model, then evaluate whether it supplies a sufficient uniform bound on vortex stretching.",
          "limitations":["Formal correctness of a passive clock statement does not establish SST's physical Swirl Clock relation.",
                         "Locally hashed files verify bytes; they do not prove that reported commands executed successfully.",
                         "The reporter does not repeat the Lean build or check the user's remote/local git history unless the local repository is accessible.",
                         "An Euler blowup example does not establish instability of every finite-core Ruban trefoil."]},
       "references":[
          {"key":"OpenAI2026Euler","citation":"OpenAI (2026), Finite Time Blowup for the Euler Equation, research preprint. https://cdn.openai.com/pdf/315b36cd-ec98-4023-8342-93345194ece1/euler.pdf"},
          {"key":"BKM1984","citation":"J. T. Beale, T. Kato, A. Majda (1984), Remarks on the breakdown of smooth solutions for the 3-D Euler equations, Commun. Math. Phys. 94, 61-66, doi:10.1007/BF01212349"},
          {"key":"GitHubFormal","citation":"OpenAI, NavierStokesAndEuler formalization (Lean 4), fork: https://github.com/Swirl-String-Theory/NavierStokesAndEuler"}],
       "raw_source":{"formal_lean":{
           "manifest_schema":manifest.get("schema"),"reported_at":manifest.get("reported_at"),
           "repo_path":repo_text,"repo_git_available":bool(repo.is_dir() and (repo/".git").exists()),
           "project_inputs":manifest.get("inputs",{}),"goals":manifest.get("goals",[]),
           "stages":fullstages,"metadata_warnings":metadata_warnings,"source_manifest_sha256":_hash(src),
           "report_generated_at_utc":datetime.now(timezone.utc).isoformat(),
           "evidence_note":"Source-attested Lean results are not independent assistant validation."}},
       "report_options":{"title":"SST Formal Verification | FV01-FV02-C2 evidence report",
           "language":"en","include_contract_appendix":True}}
    validate_contract(c)
    dest=Path(output_path).expanduser().resolve()
    if dest.exists():
        raise ContractError("FORMAL_CONTRACT_DESTINATION_EXISTS: "+str(dest))
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(canonical_json(c),encoding="utf-8")
    return dest
