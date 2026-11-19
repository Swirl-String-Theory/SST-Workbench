#!/usr/bin/env python3
"""Rebuild A075-v0.2.14 science PDF from actual per-run outputs.

Uses a Framework-v1.1-scoped TeX section layout, but does NOT invoke
Framework FREEZE/BASIC/FULL/CERTIFY or issue framework certification.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,shutil,subprocess,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]

def parse(path):
 with path.open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))
def f(row,key):return float(row[key])
def esc(s):
 for a,b in [('\\',r'\textbackslash{}'),('_',r'\_'),('&',r'\&'),('%',r'\%'),('#',r'\#')]:s=s.replace(a,b)
 return s

def build(source_dir,*,pdf=True):
 source_dir=Path(source_dir).resolve()
 rows=parse(source_dir/'GAUSS_NEWTON_CONVERGENCE.csv')
 assessment=json.loads((source_dir/'SCIENTIFIC_ASSESSMENT.json').read_text(encoding='utf8'))
 if len(rows)<3:raise RuntimeError('Need three independent runs')
 fig=source_dir/'report'/'figures';fig.mkdir(parents=True,exist_ok=True)
 ns=[int(r['N']) for r in rows]
 # Data plotted are the exact data from the immutable run CSV.
 plt.figure(figsize=(7.2,3.5))
 plt.plot(ns,[f(r,'epsilon_gl4') for r in rows],marker='o',label='Newton GL4 residual')
 plt.plot(ns,[f(r,'epsilon_gl6_refit') for r in rows],marker='x',ls='--',label='GL6 independent refit')
 plt.axhline(1e-8,linestyle=':',color='black',label='Target: 1e-8')
 plt.yscale('log');plt.xlabel('Filamentpunten N');plt.ylabel('Genormaliseerd residu')
 plt.title('Relatief-evenwichtsresidu versus rooster');plt.legend(fontsize=8);plt.tight_layout()
 plt.savefig(fig/'01_residual.pdf');plt.close()
 plt.figure(figsize=(7.2,3.5))
 for n in ns:
  log=json.loads((source_dir/f'NEWTON_N{n}.json').read_text())
  hist=log['history']
  plt.plot([r['iteration'] for r in hist if 'epsilon' in r],
           [r['epsilon'] for r in hist if 'epsilon' in r],marker='o',label=f'N={n}')
 plt.axhline(1e-8,linestyle=':',color='black',label='Toelatingsgrens')
 plt.yscale('log');plt.xlabel('Newton-iteratie');plt.ylabel('Residu epsilon')
 plt.title('Werkelijke Newton-heroptimalisatie per N');plt.legend(fontsize=8);plt.tight_layout()
 plt.savefig(fig/'02_newton_history.pdf');plt.close()
 plt.figure(figsize=(7.2,3.4))
 plt.plot(ns,[f(r,'max_edge_over_delta') for r in rows],marker='o',label='h_max / delta')
 plt.axhline(.25,color='black',ls=':',label='Drempel 0.25')
 plt.xlabel('Filamentpunten N');plt.ylabel('Maximale segmentlengte / delta')
 plt.title('Bemonstering van Rubans regularisatieschaal');plt.legend();plt.tight_layout()
 plt.savefig(fig/'03_core_resolution.pdf');plt.close()
 plt.figure(figsize=(7.2,3.5))
 plt.plot(ns,[f(r,'quad_gl4_gl6_normal_rms') for r in rows],marker='o',label='GL4 vs GL6')
 plt.axhline(1e-7,color='black',ls=':',label='Toelatingsgrens')
 plt.yscale('log');plt.xlabel('Filamentpunten N');plt.ylabel('Genormaliseerde normale veldafwijking')
 plt.title('Onafhankelijke Gauss--Legendre holdout');plt.legend();plt.tight_layout()
 plt.savefig(fig/'04_quadrature_holdout.pdf');plt.close()
 out=source_dir/'report';out.mkdir(parents=True,exist_ok=True)
 shutil.copy2(ROOT/'report'/'FALSIFIER_REPORT.tex',out/'FALSIFIER_REPORT.tex')
 auto=[]
 auto.append(r'\subsection{Gegevens rechtstreeks uit run-CSV en gate-ledger}')
 auto.append(r'\begin{tabularx}{\linewidth}{r r r r l}')
 auto.append(r'\toprule $N$ & $\varepsilon_{\rm GL4}$ & $\varepsilon_{\rm GL6}$ & $h_{\max}/\delta$ & Stop\\\midrule')
 for row in rows:
  auto.append(f"{row['N']} & {f(row,'epsilon_gl4'):.3e} & {f(row,'epsilon_gl6_refit'):.3e} & {f(row,'max_edge_over_delta'):.4f} & {esc(row['solver_status'])} \\\\")
 auto.append(r'\bottomrule\end{tabularx}')
 auto.append(r'\subsection{Werkelijke voorgeprogrammeerde gate-uitspraken}')
 auto.append(r'\begin{tabularx}{\linewidth}{>{\ttfamily}p{.49\linewidth}X}\toprule Gate & Uitkomst\\\midrule')
 for key,val in assessment['gates'].items():auto.append(esc(key)+ ' & '+r'\textsf{'+esc(val)+r'} \\')
 auto.append(r'\bottomrule\end{tabularx}')
 for ix,name,caption in [('01','residual','Residu op drie per-rooster hergeoptimaliseerde kandidaten; de horizontale lijn is de toelatingsdrempel.'),
                        ('02','newton_history','Iedere curve is een afzonderlijke Newton-berekening, geen resampling van dezelfde bevroren eindgeometrie.'),
                        ('03','core_resolution',r'Alle drie voldoen aan de vooraf gekozen engineeringgrens $h_{\max}/\delta\le0.25$.'),
                        ('04','quadrature_holdout','Verschil tussen GL4 en een aparte zespuntsimplementatie op dezelfde eindgeometrie.')]:
  auto.extend([r'\begin{figure}[H]\centering',
               r'\includegraphics[width=.87\linewidth]{figures/'+ix+'_'+name+'.pdf}',
               r'\caption{'+caption+'}',r'\end{figure}'])
 (out/'AUTO_RESULTS.tex').write_text('\n'.join(auto)+'\n',encoding='utf8')
 (out/'AUTO_SCIENCE_CONTRACT.tex').write_text('\\paragraph{Machine-register.} E1 = geometry; E2 = Ruban Eq.(9); E3 = moving equilibrium; E4 = Newton correction; E5 = residual and cross-quadrature acceptance. Each register item is mapped to code and gates S1--S8 in Section 7.\n',encoding='utf8')
 (out/'POST_RUN_DISCUSSION.tex').write_text(r'''\subsection*{Post-run observation (outside frozen protocol)}
The standalone study was executed with a fixed two-step Newton budget. It demonstrates reproducible residual reduction, but neither proves an exact continuum root nor shows that additional Newton iterations would succeed or fail. The next independent diagnostic is the Jacobian nullspace and physically admissible constraints; the spectral operator remains barred.
''',encoding='utf8')
 hashes={str(p.relative_to(source_dir)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*.tex'))}
 (out/'REPORT_INPUT_SHA256.json').write_text(json.dumps({'source_artifact':str(source_dir.name),'sha256':hashes},indent=2)+'\n')
 if pdf:
  if not shutil.which('pdflatex'):raise RuntimeError('pdflatex not installed; TeX and plots produced but PDF unavailable')
  proc=subprocess.run(['pdflatex','-halt-on-error','-interaction=nonstopmode','FALSIFIER_REPORT.tex'],cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  if proc.returncode:
   (out/'latex_build_error.log').write_text(proc.stdout,encoding='utf8')
   raise RuntimeError(proc.stdout[-1500:])
  shutil.copy2(out/'FALSIFIER_REPORT.pdf',source_dir/'FALSIFIER_REPORT.pdf')
 return source_dir/'FALSIFIER_REPORT.pdf'

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run-dir',type=Path,required=True)
 args=p.parse_args();print(build(args.run_dir))
