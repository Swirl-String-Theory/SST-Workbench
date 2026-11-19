"""Deterministic, fail-closed GUI suggestions for Euler grid/domain initialisation.

A suggestion is valid ONLY if it passes the original guard unchanged. Physical
sigma and box changes require an explicit button; unattended mode may increase
N only, with a conservative memory growth limit. Never modify a solver kernel.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass, replace
from math import ceil, isfinite
from typing import Any
import numpy as np
from .gui_runtime import RunConfig, grid_geometry_guard

MIN_SIGMA_PER_H = 1.5
SUGGESTED_SIGMA_PER_H = 1.55  # safety margin, not a physics constant
MAX_GUI_GRID = 256


def _even_ceil(n):
    n = max(16,int(ceil(float(n)-1e-12)))
    return n + (n % 2)


@dataclass(frozen=True)
class RepairSuggestion:
    key: str
    label: str
    details: str
    config: RunConfig
    changed: dict[str, tuple[float | int, float | int]]
    sigma_over_h: float
    margin_over_sigma: float
    grid_memory_factor: float
    requires_explicit_consent: bool


def diagnose(components, cfg):
    pts = np.vstack(components)
    if not np.all(np.isfinite(pts)):
        raise ValueError('GEOMETRY_NOT_FINITE: invalid knot coordinates')
    a = float(np.max(np.abs(pts)))
    margin = float(cfg.box / 2 - a)
    ratio = float(cfg.sigma * cfg.grid / cfg.box)
    reasons = []
    if margin < 4 * cfg.sigma:
        reasons.append('BOUNDARY_INITIALIZATION_RISK')
    if ratio < MIN_SIGMA_PER_H:
        reasons.append('CORE_UNDERRESOLVED')
    return {'max_abs_coordinate':a, 'margin':margin, 'required_margin':4*cfg.sigma,
            'sigma_over_h':ratio, 'required_sigma_over_h':MIN_SIGMA_PER_H,
            'codes':reasons}


def suggest_repairs(cfg: RunConfig, components, max_grid=MAX_GUI_GRID):
    """Return only *jointly valid* choices. Never present an invalid one-click fix."""
    d=diagnose(components,cfg)
    if not d['codes']:
        return []
    max_grid=min(int(max_grid),MAX_GUI_GRID)
    a=d['max_abs_coordinate']
    target=SUGGESTED_SIGMA_PER_H
    proposed=[]
    seen=set()

    def add(key,label,details,**changes):
        proposed_cfg=replace(cfg,**changes)
        try:
            proposed_cfg.validate()
            grid_geometry_guard(components, proposed_cfg)
        except (ValueError,TypeError,OverflowError):
            return
        changed={f:(getattr(cfg,f),getattr(proposed_cfg,f)) for f in ('grid','sigma','box')
                 if getattr(cfg,f)!=getattr(proposed_cfg,f)}
        if not changed:
            return
        unique=(proposed_cfg.grid,round(proposed_cfg.sigma,12),round(proposed_cfg.box,12))
        if unique in seen:return
        seen.add(unique)
        ratio=proposed_cfg.sigma*proposed_cfg.grid/proposed_cfg.box
        margin_over_sigma=(proposed_cfg.box/2-a)/proposed_cfg.sigma
        proposed.append(RepairSuggestion(key,label,details,proposed_cfg,changed,
                       ratio,margin_over_sigma,(proposed_cfg.grid/cfg.grid)**3,
                       bool('sigma' in changed or 'box' in changed)))

    n_need=_even_ceil(target*cfg.box/cfg.sigma)
    if n_need<=max_grid:
        add('N_ONLY',f'Increase N: {cfg.grid} → {n_need}',
            'Preserves sigma and box; increases numerical resolution and memory.',grid=n_need)

    sigma_need=target*cfg.box/cfg.grid
    if sigma_need>cfg.sigma:
        add('SIGMA_ONLY',f'Increase sigma: {cfg.sigma:.5g} → {sigma_need:.5g}',
            'Changes the physical core regularization; NOT an equivalent experiment.',sigma=sigma_need)

    # Shrinking a box can improve sigma/h, but only if the full tube fits.
    box_shrink=cfg.sigma*cfg.grid/target
    if box_shrink<cfg.box:
        add('BOX_SHRINK',f'Shrink box: {cfg.box:.5g} → {box_shrink:.5g}',
            'Changes the numerical domain and can introduce boundary contamination.',box=box_shrink)

    # To clear a boundary problem, increasing box at fixed N can make the core worse.
    box_expand=2*(a+4*cfg.sigma)*1.02
    if box_expand>cfg.box:
        add('BOX_EXPAND',f'Expand box: {cfg.box:.5g} → {box_expand:.5g}',
            'Adds boundary clearance; only offered if sigma/h remains valid.',box=box_expand)
        n_expand=max(cfg.grid,_even_ceil(target*box_expand/cfg.sigma))
        if n_expand<=max_grid:
            add('BOX_AND_N',f'Expand box + N: L={box_expand:.5g}, N={n_expand}',
                'Fixes both clearance and grid resolution; greater memory cost.',box=box_expand,grid=n_expand)

    # Smaller sigma improves boundary clearance but generally requires larger N.
    if a<cfg.box/2:
        sigma_upper=(cfg.box/2-a)/4
        if sigma_upper<cfg.sigma:
            sigma_smaller=sigma_upper*.98
            if sigma_smaller>0:
                add('SIGMA_REDUCE',f'Reduce sigma: {cfg.sigma:.5g} → {sigma_smaller:.5g}',
                    'Changes the physical core; only offered if sigma/h still passes.',sigma=sigma_smaller)
                n_smaller=_even_ceil(target*cfg.box/sigma_smaller)
                if n_smaller<=max_grid:
                    add('SIGMA_AND_N',f'Reduce sigma + N: sigma={sigma_smaller:.5g}, N={n_smaller}',
                        'Fixes boundary and grid; core model changes.',sigma=sigma_smaller,grid=n_smaller)

    return proposed


def preferred_autofix(suggestions, maximum_grid_memory_factor=4.):
    """Unattended opt-in only changes discretization N, never the physical model."""
    return next((p for p in suggestions if p.key=='N_ONLY'
                 and p.grid_memory_factor<=maximum_grid_memory_factor),None)


def with_repair_provenance(original:RunConfig, proposal:RepairSuggestion, mode:str):
    before=asdict(original)
    before.pop('repair_record',None)
    after=asdict(proposal.config)
    after.pop('repair_record',None)
    record={'schema':'GUI_INPUT_REPAIR_V1','mode':mode,
            'reason':'GRID_OR_BOUNDARY_GUARD','strategy':proposal.key,
            'original_config':before,'effective_config':after,
            'field_changes':{k:{'before':v[0],'after':v[1]} for k,v in proposal.changed.items()},
            'sigma_over_h_after':proposal.sigma_over_h,
            'margin_over_sigma_after':proposal.margin_over_sigma,
            'grid_memory_factor_estimate':proposal.grid_memory_factor,
            'physical_inputs_changed':proposal.requires_explicit_consent,
            'note':'Technical numerical admissibility only, NOT Euler physical certification'}
    return replace(proposal.config,repair_record=record)
