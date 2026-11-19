# Methode: materieel Ruban-traject, topologie- en G3-gates

## Basisdynamica

In een vast kubisch periodiek domein geldt het ongedwongen incompressibele Euler-systeem

\[
\partial_t\mathbf u+\mathbb P[(\mathbf u\cdot\nabla)\mathbf u]=0,
\qquad \nabla\cdot\mathbf u=0.
\]

De materiële markerpositie voldoet aan \(\mathrm d\mathbf X/\mathrm dt=\mathbf u(\mathbf X,t)\). De snelheid wordt trilineair geïnterpoleerd; tijdintegratie gebruikt dezelfde 4 RK4-tijdstippen als de Euler-basis. Dit is numerieke Lagrange-advektie, niet per definitie de advektie van een exacte vorticiteitslijn. Voor echte vortexlijnen volgt de ideale transportwet:

\[
\partial_t\boldsymbol\omega=\nabla\times(\mathbf u\times\boldsymbol\omega),
\]

mits er een voldoende regelmatige Euler-oplossing bestaat. De Gaussische rasterisatie van een filament garandeert niet dat de oorspronkelijke geometrische curve tangent aan de gediscretiseerde \(\boldsymbol\omega\) is.

## Vortexlijnen versus materiële polygonen

Een werkelijk uit het vorticiteitsveld geïdentificeerde kernbuissurface is nodig voor een fysieke knoopclaim. Hier is de Ruban-centerline een **materieel tracerpolygon**. Op iedere tijdstap worden enkele ringmarkers meegevoerd; hun doorsnede is alleen een geometrische approximering. Een middenlijn is één curve en bewijst niet dat de hele buis knoopvrij of contactvrij blijft. De Alexander-knoopdeterminant \(|\Delta_K(-1)|=3\) voor de trefoil wordt via Fox-kleuring op generieke diagramprojecties berekend. Deze determinant is een **onvolledige** invariant: verschillende knopen kunnen dezelfde determinant hebben, en tussen meettijdstippen kan een onderopgeloste numerieke crossing optreden. Daarom blijft `material_vortex_tube_certified=false`.

De Kelvin-circulatiediagnostiek is \(\Gamma_j(t)\simeq\sum_m \mathbf u[(\mathbf X_{j,m}+\mathbf X_{j,m+1})/2,t]\cdot(\mathbf X_{j,m+1}-\mathbf X_{j,m})\). Een gesloten *materiële* contour heeft onder ideale Euler-dynamica constante circulatie. Deze numerieke benadering vereist ringpunten-, tijdstap- en veldinterpolatieconvergentie.

## Terugkeercriterium zonder kortetijdvals-positieven

Geometrische vormresiduen worden alleen als kandidaat behandeld als eerst een excursie groter dan \(\epsilon_e\) optreedt en later \(d(t)\) een **strikt interieur** lokaal minimum heeft met \(d(t)<\epsilon_r\), \(t>t_{\min}\). Geen t=0, geen eindpunt en geen slechts monotone groei. Rotatie/translatie verwijderen dient alleen om vorm te vergelijken; voor een volledig periodiek Euler-veld moet afzonderlijk gecontroleerd worden dat het veld zelf terugkeert binnen de *werkelijke symmetriegroep* van het domein.

## Dimensies

Bij dimensieloze invoer \(R_0=1\), \(\Gamma=2\pi\) en periodieke box \(L=5\) geldt \(t_*=R_0^2/\Gamma\); conclusies zijn in solver-eenheden. De gekozen numerieke ringradius \(r_m=0.06\) is niet een fysische canonieke \(r_c\). De Gaussian core width \(a=0.12\) is niet de oudere Ruban-filamentregularisatie \(\delta=0.05\).

## Grenzen

Kabsch-geometriefit maakt geen ruimte-rotatiesymmetrie van de kubische periodieke Euler-vergelijking. Het online geheugen is begrensd in de simulatieduur; het blijft \(O(N^3)\) in de ruimtelijke resolutie. Bij langdurige runs kan schijfruimte voor JSONL met het aantal samples groeien. Geen eigenwaarden/Floquet of werkelijke hardware-GPU-runs in v0.1.4.

## Referenties

```latex
\begin{thebibliography}{9}
\bibitem{Helmholtz1858} H. von Helmholtz (1858), Uber Integrale der hydrodynamischen Gleichungen, welche den Wirbelbewegungen entsprechen, Journal fur die reine und angewandte Mathematik 55, 25--55. doi:10.1515/crll.1858.55.25.
\bibitem{Kelvin1869} W. Thomson (Lord Kelvin) (1869), On Vortex Motion, Transactions of the Royal Society of Edinburgh 25, 217--260. doi:10.1017/S0080456800028179.
\bibitem{Saffman1992} P. G. Saffman (1992), Vortex Dynamics, Cambridge University Press. doi:10.1017/CBO9780511624062.
\bibitem{Cantwell2013} B. J. Cantwell (2013), Elements of Potential Flow, AA200 Course Notes, Stanford University, Section 10.9, Virtual Mass.
\end{thebibliography}
```
