"""Pinned E010 v0.4.0, v0.1.0 Universal Atlas Adapter read-only access.
No analytic geometry may be substituted when an E010 record is required.
"""
from __future__ import annotations
from pathlib import Path
import hashlib,json
import numpy as np

def get_seed(root: Path,cfg: dict,identity: str|None=None,allow_research=False):
    from sst_falsifier.pklsa_integration import with_bridge
    def read(reader,paths):
        ids=([identity] if identity else reader.query(topology='3_1',collection='historical_v031',limit=1))
        if len(ids)!=1:raise RuntimeError('No uniquely resolved E010 trefoil 3_1 seed')
        ident=ids[0]
        rec=reader.describe(ident,allow_research=allow_research)
        parts=reader.load(ident,allow_research=allow_research)
        arrays=[np.asarray(a,dtype=np.float64) for a in parts]
        if any(a.ndim!=2 or a.shape[1]!=3 or not np.isfinite(a).all() for a in arrays):
            raise ValueError('E010 returned invalid float64 XYZ geometry')
        if rec.get('research_only') and not allow_research:raise RuntimeError('Research-only seed not admitted')
        return {'id':ident,'record':rec,'index_sha256':reader.index_sha,
                'arrays':arrays,'source_path':str(paths['atlas']),
                'research_only':bool(rec.get('research_only'))}
    return with_bridge(root,cfg,read)
