from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]

def test_template_sections_complete_and_no_todos():
 t=(ROOT/'report/FALSIFIER_REPORT.tex').read_text(encoding='utf8')
 for label in ('IDENTIFICATION','QUESTION','HYPOTHESES','ASSUMPTIONS','SYMBOLS','EQUATIONS','ALGORITHM','SOURCES','GATES','NUMERICS','BACKENDS','BLINDNESS','STATISTICS','RESULTS','INTERPRETATION','REPRODUCIBILITY'):
  assert 'SST-REPORT-SECTION:'+label in t
 for marker in ('REPLACE_BEFORE_FREEZE','TODO_SCIENCE',r'\SSTTODO{'):
  assert marker not in t

def test_run_source_includes_true_gl_field_in_newton():
 t=(ROOT/'ruban_equilibrium/gauss_newton.py').read_text(encoding='utf8')
 assert 'field_gauss_fast(xx,delta=delta,order=4)' in t
 assert 'evaluate_and_jvp' in t
 assert 'np.stack((-xyz[:,1],xyz[:,0])' in t
