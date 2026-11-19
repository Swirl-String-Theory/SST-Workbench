"""Explicit, testable GUI simulation profiles; no hidden parameter changes.

Presets change discretization or physical inputs ONLY when the user presses Apply.
Backend and geometry are deliberately preserved. These are screening settings;
they are not scientifically certified convergence configurations.
"""
from __future__ import annotations
from dataclasses import replace
from .gui_runtime import RunConfig

RUN_PROFILES={
  'Manual / unchanged':None,
  'Smoke | 48³ | t=.006':(48,6.0,.4,1.0,1.0,.0005,.006),
  'Grid | 64³ | t=.006':(64,6.0,.4,1.0,1.0,.00025,.006),
  'Grid | 80³ | t=.006':(80,6.0,.4,1.0,1.0,.00025,.006),
  'Grid | 96³ | t=.006':(96,6.0,.4,1.0,1.0,.00025,.006),
  'Grid | 112³ | t=.006':(112,6.0,.4,1.0,1.0,.00025,.006),
  'Grid | 128³ | t=.006':(128,6.0,.4,1.0,1.0,.00025,.006),
  'Dynamics | 96³ | t=.030':(96,6.0,.4,1.0,1.0,.00025,.030),
    'Grid | 96³ | t=.006':(96,6.0,.4,1.0,1.0,.00025,.006),
}

def profile_candidate(cfg:RunConfig,name:str)->RunConfig:
    if name not in RUN_PROFILES:raise ValueError('Unknown run preset')
    values=RUN_PROFILES[name]
    if values is None:return cfg
    n,box,sigma,gamma,rho,dt,tend=values
    return replace(cfg,grid=n,box=box,sigma=sigma,circulation=gamma,density=rho,
                   dt_cap=dt,final_time=tend,repair_record=None).validate()

def format_profile_fields(cfg:RunConfig)->dict[str,str]:
    return {'grid':str(cfg.grid),'box':f'{cfg.box:.2f}',
            'sigma':f'{cfg.sigma:.4f}','gamma':f'{cfg.circulation:.3f}',
            'density':f'{cfg.density:.3f}','dt':f'{cfg.dt_cap:.5f}',
            'tend':f'{cfg.final_time:.4f}'}
