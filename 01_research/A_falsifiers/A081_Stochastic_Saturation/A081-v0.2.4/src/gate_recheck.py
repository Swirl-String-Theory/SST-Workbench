"""Evidence-only G5 gate reevaluation for archived A081 convergence runs.

No Euler/CUDA/XPU solver is imported, probed, or invoked.  This module
rechecks the prior ZIP sidecar and each available backend via the
existing strict resume validators, then writes a new, separate audit ZIP.
It never edits the original archive or silently promotes the physical verdict.
"""
from __future__ import annotations
import argparse
import datetime
import hashlib
import json
import tempfile
from pathlib import Path

from .analysis import InvalidEvidence
from .output_paths import output_base
from .resume import read_verified_prior, reuse_from_archive
from .run_report import package
from .suite import VERSION, scenarios, convergence_summary

ROOT = Path(__file__).resolve().parents[1]
PREFIX = f'A081-{VERSION}'


def recheck_archive(source_archive, *, destination=None, temporary_root=None):
    previous_zip, archive_hash, previous_id, previous = read_verified_prior(source_archive)
    suite = previous.get('suite')
    if suite not in ('convergence', 'qualification'):
        raise InvalidEvidence('G5_RECHECK_REQUIRES_FULL_CONVERGENCE_OR_QUALIFICATION')
    if previous.get('status') != 'DUAL_BACKEND_SCREENS_COMPLETED' or not previous.get('full_suite_requested'):
        raise InvalidEvidence('G5_RECHECK_REQUIRES_COMPLETED_DUAL_BACKEND_FULL_SUITE')
    if previous.get('gpu_requested') not in ('arc', 'cuda'):
        raise InvalidEvidence('G5_RECHECK_GPU_BACKEND_UNKNOWN')
    required = ('G1_REFERENCE_PYTHON_EULER','G2_DEVICE_GPU_EULER','G3_BACKEND_PARITY')
    if tuple(previous.get('gates',{}).get(gate) for gate in required) != ('PASS','PASS','SCREEN_PASS'):
        raise InvalidEvidence('G5_RECHECK_MISSING_HISTORICAL_DUAL_BACKEND_EVIDENCE')
    requested = scenarios(suite)
    sources = previous.get('source') or {}
    if not sources:
        raise InvalidEvidence('G5_RECHECK_NO_PREVIOUS_SOURCE_FINGERPRINTS')
    cfg=json.loads((ROOT/'configs'/'falsifier.json').read_text(encoding='utf8'))
    base=output_base(ROOT,destination)
    with tempfile.TemporaryDirectory(prefix='a081_g5_',dir=temporary_root) as tempdir:
        temp=Path(tempdir)
        verified=reuse_from_archive(previous_zip,archive_hash,previous_id,previous,
                                    sources,suite,previous['gpu_requested'],requested,temp/'verified')
        expected={(sc.id,backend) for sc in requested for backend in ('backend_py','backend_gpu')}
        if set(verified)!=expected:
            missing=sorted(expected-set(verified))
            raise InvalidEvidence('G5_RECHECK_MISSING_VERIFIED_BACKENDS '+repr(missing))
        reference={sc.id:{'scenario':sc,'trace':verified[(sc.id,'backend_py')]['trace']} for sc in requested}
        device={sc.id:{'scenario':sc,'trace':verified[(sc.id,'backend_gpu')]['trace']} for sc in requested}
        summaries={
            'python':convergence_summary(reference,threshold=cfg['convergence_relative_tolerance'],minimum_samples=cfg['minimum_time_samples']),
            'gpu':convergence_summary(device,threshold=cfg['convergence_relative_tolerance'],minimum_samples=cfg['minimum_time_samples'])
        }
        g5=('Q_CONVERGENCE_SCREEN_ONLY' if all(
              summaries[backend][axis]['status']=='SCREEN_PASS'
              for backend in ('python','gpu') for axis in ('spatial','temporal'))
              else 'NOT_QUALIFIED')
        # Source files are not available in this offline operation. The old
        # source lock is copied for provenance, not reverified against a local tree.
        stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        out=temp/stamp
        out.mkdir()
        old_ledger_bytes=None
        import zipfile
        with zipfile.ZipFile(previous_zip) as z:
            old_ledger_bytes=z.read(f'{previous_id}/result_ledger.json')
        verified_artifacts=[{
            'scenario_id':sc.id,
            'backend':backend,
            'trajectory_sha256':verified[(sc.id,backend)]['trace']['sha256'],
            'evidence':'PRIOR_VERIFIED_EXECUTION_NO_NEW_SOLVE'
        } for sc in requested for backend in ('backend_py','backend_gpu')]
        report={
            'schema':'SST-A081-V0.2.4-G5-RECHECK-1',
            'catalog_id':'A081','version':VERSION,'run_id':stamp,
            'status':'OFFLINE_G5_RECHECK_COMPLETED_NO_NEW_EULER_SOLVE',
            'physics_status':'UNRESOLVED',
            'operation':'OFFLINE_REANALYSIS_FROM_IMMUTABLE_PREVIOUS_EVIDENCE',
            'original':{'version':previous.get('version'),'run_id':previous_id,
                        'archive_name':previous_zip.name,'archive_sha256':archive_hash,
                        'result_ledger_sha256':hashlib.sha256(old_ledger_bytes).hexdigest(),
                        'solver_status':previous.get('status'),'gates':previous.get('gates'),
                        'source_hashes_declared_in_previous_run':sources},
            'backend_requested':previous['gpu_requested'],'suite':suite,
            'backend_results_verified':len(verified),
            'verified_artifacts':verified_artifacts,
            'gate_recheck':{'G5_SPACE_TIME_CORE_BOX':g5,
                            'previous':previous.get('gates',{}).get('G5_SPACE_TIME_CORE_BOX'),
                            'note':'G5 is an observable-level screen only, not material-vorticity or physics certification'},
            'original_convergence':previous.get('convergence',{}),
            'recomputed_convergence':summaries,
            'unmodified_scientific_gates':{
                'G6_NONLOCAL_REENCOUNTERS':previous.get('gates',{}).get('G6_NONLOCAL_REENCOUNTERS','NOT_EVALUATED'),
                'G7_MATERIAL_VORTICITY':'NOT_EXECUTED',
                'G8_FRAMEWORK_CERTIFICATION':'NOT_EXECUTED',
                'G9_SATURATION_FALSIFICATION':'NOT_EVALUABLE'},
            'limitations':[
                'The previous G0/G1/G2/G3/G4 statuses are historical, NOT new executions.',
                'Each reused provider output and raw trajectory was independently SHA-256 checked against archived manifests.',
                'External generator, Canonical Framework, and A075 source trees were NOT checked locally during offline reanalysis.',
                'No new Euler computation, GPU device operation, or framework parity calculation occurred.',
                'Spatial resolution, core sensitivity, material vorticity, and physical saturation remain unresolved.'
            ]
        }
        (out/'result_ledger.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf8')
        (out/'original_ledger_sha256.txt').write_text(report['original']['result_ledger_sha256']+'  original/result_ledger.json\n')
        (out/'gate_patch_summary.md').write_text(_markdown_summary(report),encoding='utf8')
        pdf=write_report(out,report)
        archive=base/f'{PREFIX}-{stamp}.zip'
        package(out,base,archive)
        print('A081_RECHECK_STATUS='+report['status'])
        print('A081_VERIFIED_BACKENDS='+str(len(verified)))
        print('A081_G5='+g5)
        for backend in ('python','gpu'):
            print(f'A081_{backend.upper()}_TEMPORAL='+summaries[backend]['temporal']['status'])
            print(f'A081_{backend.upper()}_SPATIAL='+summaries[backend]['spatial']['status'])
        print('A081_ARCHIVE='+str(archive))
        return report, archive


def _markdown_summary(report):
    sums=report['recomputed_convergence']
    lines=[f"# A081 {VERSION} - archived G5 gate reevaluation",'',
        'Status: **OFFLINE_RECHECK_ONLY - NO_NEW_EULER_OR_GPU_EXECUTION**',
        f"Prior archive: `{report['original']['archive_name']}`",
        f"Prior SHA-256: `{report['original']['archive_sha256']}`",
        f"Verified backend artifacts: {report['backend_results_verified']}",
        '', '| Gate | Previous | Corrected |', '|---|---|---|']
    for b in ('python','gpu'):
        for axis in ('spatial','temporal','core','box'):
            lines.append(f"| {b}/{axis} | {report['original_convergence'].get(b,{}).get(axis,{}).get('status','?')} | {sums[b][axis]['status']} |")
    lines.extend(['',f"G5 overall: **{report['gate_recheck']['G5_SPACE_TIME_CORE_BOX']}**",
      'G7 material vorticity: NOT_EXECUTED; G8 certification: NOT_EXECUTED; G9 saturation: NOT_EVALUABLE.',
      'The corrected time gate compares finest-minus-middle vs middle-minus-coarse.',
      'No physical certification, recalculation of original numerical solutions, or promotion of original run results occurs.',
      ''])
    return '\n'.join(lines)


def write_report(out, report):
    """A compact PDF summary of this *reanalysis* only."""
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_LEFT
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
    from reportlab.lib.units import cm
    import html
    doc=out/f'A081_Stochastic_Saturation_{VERSION}_G5_RECHECK_REPORT.pdf'
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='smallgate',parent=styles['BodyText'],fontSize=8.5,leading=12))
    p=lambda s:Paragraph(html.escape(str(s)),styles['smallgate'])
    story=[Paragraph(f'A081 {VERSION} - G5 Gate Reassessment',styles['Title']),
           Spacer(1,8), p('Offline audit - NO NEW Python, Intel Arc, or CUDA Euler calculation.'),
           p('Prior: '+report['original']['archive_name']),
           p('Prior archive SHA-256: '+report['original']['archive_sha256']),
           p('Independently revalidated archived backend results: '+str(report['backend_results_verified'])),
           Spacer(1,10),Paragraph('Corrected numerical screens',styles['Heading2'])]
    rows=[[p('Backend / screen'),p('Old'),p('Corrected')]]
    for b in ('python','gpu'):
        for axis in ('spatial','temporal','core','box'):
            rows.append([p(b+'/'+axis),p(report['original_convergence'].get(b,{}).get(axis,{}).get('status','?')),
                         p(report['recomputed_convergence'][b][axis]['status'])])
    table=Table(rows,colWidths=[7*cm,4.7*cm,4.7*cm],repeatRows=1,hAlign='LEFT')
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e6edf3')),
                ('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    story.extend([table,Spacer(1,12),p('G5 gate: '+report['gate_recheck']['G5_SPACE_TIME_CORE_BOX']),
       p('G7 material-vorticity transport: NOT_EXECUTED; G8 certification: NOT_EXECUTED; G9 saturation hypothesis: NOT_EVALUABLE.'),
       Spacer(1,7),Paragraph('Audit interpretation',styles['Heading2']),
       p('In prior v0.2.3, time-step keys were sorted from fine to coarse. The code incorrectly tested the coarse pair for decreasing error. The patch tests the fine pair instead and preserves spatial, core and box gate semantics.'),
       p('The physical conclusion remains UNRESOLVED: the core is under-resolved and only passive marker geometry was tracked.'),
       p('Historical source hashes and solver statuses are carried as provenance and are not new source or backend validation.')])
    SimpleDocTemplate(str(doc),pagesize=(21*cm,29.7*cm),leftMargin=1.8*cm,rightMargin=1.8*cm,topMargin=1.7*cm,bottomMargin=1.7*cm).build(story)
    return doc


def main(argv=None):
    ap=argparse.ArgumentParser(description='Offline verified v0.2.3 archived G5 gate reevaluation: zero solver calls')
    ap.add_argument('--archive',required=True,help='Existing A081 ZIP with adjacent .zip.sha256')
    ap.add_argument('--output-base',help='Default ../A081-v0.2.4_outputs')
    ap.add_argument('--temp-base',help='Optional existing short parent for temporary extraction')
    opt=ap.parse_args(argv)
    recheck_archive(opt.archive,destination=opt.output_base,temporary_root=opt.temp_base)
    return 0

if __name__=='__main__':raise SystemExit(main())
