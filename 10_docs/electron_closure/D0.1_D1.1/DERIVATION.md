# D1.1 · Translationele inertie van de finite-core Ruban Trefoil

3 december 2026 · Theoretische onderbouwing · D1-uitvoering **BLOCKED**

**VAST** duidt een identiteit of een bewezen relatie binnen de genoemde hypotheses aan. **DEF** is een definitie, **POST** een modelkeuze, **COND** een gevolg met open aannames, **HYP** een toetsbare fysische hypothese, **CAL** een empirisch geankerde invoer en **OPEN** ontbrekend bewijs. De orthodoxe referentie is Euler in vrije ruimte. De identificatie van een Ruban-knoop met een elektron is HYP. Herkomst en versiegrenzen staan in [PROVENANCE.md](PROVENANCE.md).

## 1. Energie, impuls en hun randtermen

**POST.** Het pilotmodel is een homogene vloeistof met constante positieve modelcoëfficiënt $\rho_{\rm Eul}$, in SI uitgedrukt in kg m$^{-3}$. Dit symbool duidt uitsluitend de coëfficiënt van dit Euler-model aan. We werken zonder wanden, externe krachten of achtergrondstroming op $\mathbb R^3$, in het frame met $u_\infty=0$. Neem een gladde, gelokaliseerde, solenoïdale vorticiteit $\omega=\nabla\times u$. Compacte drager of snelle afname met eindige eerste en tweede momenten, en de bijbehorende afname van afgeleiden, volstaan voor de volgende integraalidentiteiten. De snelheidsstaart is doorgaans $O(|x|^{-3})$. Voor een snel afnemende bron met $P=0$ valt de dipoolterm weg en volgt $O(|x|^{-4})$.

**VAST.** Neem $q=(p-p_\infty)/\rho_{\rm Eul}$. Euler geeft
$$
\partial_t u+(u\cdot\nabla)u=-\nabla q,\qquad
\nabla\cdot u=0,\qquad
\partial_t\omega=\nabla\times(u\times\omega).
$$
Vermenigvuldig de eerste vergelijking met $\rho_{\rm Eul}u$. Het resultaat is $\partial_t(\rho_{\rm Eul}|u|^2/2)+\nabla\cdot[\rho_{\rm Eul}u(|u|^2/2+q)]=0$. Bij verdwijnende flux op oneindig blijft de kinetische energie behouden. De Coulomb-potentiaal $A=(-\Delta)^{-1}\omega$ voldoet aan $\nabla\cdot A=0$ en $u=\nabla\times A$. Integratie per delen geeft $\int A\cdot\omega=\int |u|^2$ zodra $\int_{\partial B_R}n\cdot(u\times A)\to0$. Met de vrije-ruimte-Greenfunctie $G(x)=1/(4\pi|x|)$ volgt
$$
E[\omega]=\frac{\rho_{\rm Eul}}{2}\int |u|^2\,d^3x
=\frac{\rho_{\rm Eul}}{8\pi}\iint
\frac{\omega(x)\cdot\omega(y)}{|x-y|}\,d^3x\,d^3y,\qquad
P[\omega]=I_K[\omega]=\frac{\rho_{\rm Eul}}{2}\int x\times\omega\,d^3x.
$$
$E$ heeft eenheid J en $P$ kg m s$^{-1}$. De energienul is de stilstaande vorticiteitsvrije drager. Een ad-hoc constante verandert de K-test, ook al laat die de Euler-vergelijking invariant.

Voor gladde afnemende $f$ geeft integratie per delen $\int x\times(\nabla\times f)=2\int f$. Daarmee is $\dot P=\rho_{\rm Eul}\int u\times\omega=0$, omdat $u\times\omega=\nabla(|u|^2/2)-(u\cdot\nabla)u$ en de oppervlaktefluxen van $|u|^2n/2$ en $u(u\cdot n)$ verdwijnen. Uit $\nabla\cdot\omega=0$ en lokalisatie volgt $\int\omega_i=\int\nabla\cdot(x_i\omega)=0$. Een oorsprongsverplaatsing verandert $P$ daarom niet. Op een begrensd gebied $D$ geldt de exacte relatie
$$
I_{K,D}=\rho_{\rm Eul}\int_D u\,d^3x+\frac{\rho_{\rm Eul}}2
\int_{\partial D}\!\big[(x\cdot u)n-(x\cdot n)u\big]\,dS.
$$
De oppervlaktebijdrage kan voor de dipoolstaart eindig blijven. De volumetrische gemiddelde snelheid en de nulmodus van een periodieke FFT bepalen dus geen vrije-ruimte-impuls. Een wand, periodieke beelddragers of een opgelegde terugstroom wijzigen het variatieprobleem en vragen een apart onderbouwde limiet. Voor vorteximpuls en energiemethoden zie [Saffman, Vortex Dynamics](https://doi.org/10.1017/CBO9780511624063) en [Burton en Douglas, Vortex-rings of prescribed impulse](https://www.cambridge.org/core/journals/mathematical-proceedings-of-the-cambridge-philosophical-society/article/abs/vortexrings-of-prescribed-impulse/287D3534E67C67F236580236AA95CB14).

## 2. Het energie–impulsfunctionaal op de isovorticale baan

**VAST.** De Euler-evolutie transporteert vorticiteit als flux. Voor een gladde volume-behoudende diffeomorfie $\varphi$ is $\omega_\varphi(\varphi(x))=D\varphi(x)\omega(x)$. Een solenoïdale virtuele verplaatsing $\xi$ geeft $\delta_\xi\omega=\nabla\times(\xi\times\omega)$. Gebruik compacte testvelden en geschikte afname voor de fluxintegraties. Deze variaties houden de materiële vortexstructuur, circulaties van meegevoerde lussen, heliciteit en topologische klasse vast zolang de gladde representatie geldig blijft. Eén getal voor circulatie of heliciteit selecteert de volledige baan niet. Het seedprofiel legt de beginvorticiteit vast. Euler mag de doorsnede vervormen bij voortzetting. Een extra hard vastgezette puntwaarde, profielvorm of tube-radius vereist een extra fysische constraint en verandert mogelijk de voortzetting.

Uit de symmetrie van $G$ volgt $\delta E=\rho_{\rm Eul}\int A\cdot\delta\omega$. Kies $A_U=U\times x/2$ zodat $\nabla\times A_U=U$ en $U\cdot P=\rho_{\rm Eul}\int A_U\cdot\omega$. Dan geldt
$$
\delta_\xi(E-U\cdot P)=\rho_{\rm Eul}\int (u-U)\cdot(\xi\times\omega)\,d^3x
=\rho_{\rm Eul}\int \xi\cdot[\omega\times(u-U)]\,d^3x .
$$
Stationariteit tegen alle solenoïdale $\xi$ betekent $\nabla\times[(u-U)\times\omega]=0$. Op $\mathbb R^3$ is het bijbehorende gesloten veld een gradiënt. Equivalent is $\nabla\times(u\times\omega)+(U\cdot\nabla)\omega=0$, precies de Euler-vorticiteitsvergelijking voor $\omega(x-Ut)$. De druk volgt uit $(u-U)\cdot\nabla u=-\nabla q$. Dit is een stationariteitsprincipe en zegt op zichzelf niets over een minimum of stabiliteit.

Dezelfde identiteit geeft de generator. Een functionaal met vorticiteitsgradiënt $\rho_{\rm Eul}A_F$ genereert op de Euler-baan $\partial_t\omega=\nabla\times[(\nabla\times A_F)\times\omega]$. Voor $F=U\cdot P$ geeft dit $-(U\cdot\nabla)\omega$, de infinitesimale vertaling. Daarmee is $I_K$ momentum voor de Euler-only vertalingen onder deze randvoorwaarden. De constante is vastgelegd door de vorticiteitsvrije referentie en de impulsintegraal. Extra SST-sectoren zouden hun energie en vertalingsgenerator samen uit dezelfde dynamica moeten leveren. Een afgeleide horn-normalisatie heeft hier geen rol.

## 3. Fysieke rust en de bevroren seed

**DEF.** De gezochte resttoestand is een niet-triviale Euler-oplossing met $U=0$, $P=0$ en $E_0>0$ bij $u_\infty=0$. Zij moet Euler-stationair zijn, met stabiele of expliciet gekwalificeerde interne toestand, en behoren tot de fysisch gekozen isovorticale baan van het seedveld. Een roterende of periodiek terugkerende vorm heeft extra dynamische variabelen. Een boost voegt in het nieuwe frame een niet-nul achtergrondstroom toe. Een oorsprongsverplaatsing, rotatie of impuls-offset kan de niet-nul norm van de oorspronkelijke $I_K$ niet opheffen. Een ongedwongen Euler-traject behoudt $P$.

**VAST voor het vrije-ruimte seedmodel.** Zet $L=R_0$, $b=77/500$ en
$$
X(\theta)=L\big((1+b\cos3\theta)\cos2\theta,\,
(1+b\cos3\theta)\sin2\theta,\,b\sin3\theta\big).
$$
Voor de circulatiestroom $\omega_{\rm fil}=\Gamma\oint \delta(x-X)\,dX$ is $P=\rho_{\rm Eul}\Gamma\,\frac12\oint X\times dX$. Bij convolutie met een genormaliseerde, gecentreerde, snel afnemende scalaire kern blijft de eerste momentintegraal exact gelijk. De andere componenten verdwijnen door de discrete rotatiesymmetrie. Voor de axiale component geldt $X_xdX_y-X_ydX_x=2L^2(1+b\cos3\theta)^2\,d\theta$, zodat
$$
\frac{P}{\rho_{\rm Eul}\Gamma L^2}
=2\pi(1+b^2/2)e_z \simeq 6.35769131855\,e_z.
$$
Voor de vastgelegde oriëntatie en $\Gamma\ne0$ sluit dit de vrije-ruimte Gaussiaanse lift van de nominale curve zelf uit als rusttoestand. De omgekeerde oriëntatie geeft tegengesteld teken bij gelijke circulatieconventie. Ook een voldoende kleine veldomgeving is uitgesloten, want $|\Delta P|\le (\rho_{\rm Eul}/2)\int |x|\,|\Delta\omega|$. De discrete lijnintegraal over de bevroren 2048-puntscurve geeft $6.35765075535$ voor de axiale oppervlaktefactor. De 4096-puntsresolutievariant geeft $6.35768117774$. Beide dwarscomponenten zijn kleiner dan $2\times10^{-16}$ in absolute waarde. Dit eerste moment is geen knoopinvariant. Een andere, voldoende grote isovorticale vervorming met $P=0$ zou nog afzonderlijk aan de Euler-evenwichtsvergelijking moeten voldoen. Seed-impuls sluit evenmin uit dat een **geparametriseerde familie van verschillende initiële evenwichten** uiteenlopende impulsen heeft. Een filamentvoorspelling over levensduur, een bewegende balans of een trajectsimulatie levert geen bewijs voor zo'n rusttak. Zie [Ruban, Long-lived quantum vortex knots](https://arxiv.org/abs/1801.04822).

**COND voor een afzonderlijke klasse van materiële buizen.** Neem een tube die werkelijk door gesloten, gladde vorticiteitslijnen $X_b$ wordt gefolieerd, met eenduidige getekende meridionale fluxmaat $d\Gamma(b)$ per vezel. Euler-fluxtransport maakt die maat onafhankelijk van de gekozen doorsnede. In buiscoördinaten schrijft de impulsintegraal zich dan als $\rho_{\rm Eul}\int[\frac12\oint X_b\times dX_b]\,d\Gamma(b)$. Indien alle vezels een positieve azimutale winding met monotone azimut hebben, $\varpi>0$ houden en de fluxmaat positief is, volgt $P_z=\frac12\rho_{\rm Eul}\int\oint\varpi^2\,d\phi\,d\Gamma(b)>0$. Dit sluit rust uit zolang een ansatz die voorwaarden bewaart. Op de hele isovorticale baan is die monotoniciteit geen invariant en voor de Gaussiaanse lift is de veronderstelde foliatie niet aangetoond.

**VAST als noodzakelijke restcheck.** Voor compact gelokaliseerde vorticiteit geldt buiten de bron in rust $q=-|u|^2/2$ bij de gekozen druknul. Voor snelle afname volstaat een drukstaart met verdwijnend eerste stressmoment op de buitengrens. Uit $\partial_j(u_i u_j+q\delta_{ij})=0$ volgt door te testen met $x_k$ en de oppervlakteflux te nemen
$$
\int u_i u_k\,d^3x=-\delta_{ik}\int q\,d^3x
=\frac{\delta_{ik}}{3}\int |u|^2\,d^3x .
$$
Deze tensorvoorwaarde is noodzakelijk voor rust bij de opgegeven afname. Ze is onafhankelijk van de K-test. Niet-triviale stationaire Euler-stromingen met compacte snelheid bestaan, maar dat bestaan betreft andere velden. De resultaten over geknoopte Beltrami-buizen met snelheden van orde $1/|x|$ geven geen eindige energie voor de hier gekozen klasse. [Constantin, La en Vicol](https://arxiv.org/abs/1903.11699), [Gavrilov](https://arxiv.org/abs/1810.08020), [Enciso en Peralta-Salas](https://arxiv.org/abs/1210.6271).

**COND.** Een bruikbare branch vraagt één expliciet opgelost veld $\omega_0$ bij $P=U=0$, identificatie van dezelfde interne toestand via een vaste isovorticale baan en een gladde voortzetting waarin alle drie impulsrichtingen onafhankelijk realiseerbaar zijn. Op de volledige gladde baan is $D P$ surjectief voor elk niet-triviaal gelokaliseerd veld. Als $a\cdot D P[\xi]=0$ voor alle solenoïdale $\xi$, dan is $\nabla\times(a\times\omega)=-(a\cdot\nabla)\omega=0$. Een veld dat invariant is langs een niet-nul richting en in die richting afneemt is nul. Deze rangredenering geldt voor de ongereduceerde variaties. Een ansatz, extra integralenconstraints of gauge-reductie kan wel rang verliezen. Rang van $D P$ bewijst evenmin de oplosbaarheid van de gelineariseerde stationariteitsvergelijking. **OPEN.** Een restoplossing op de gekozen seedbaan, haar stabiliteit en de vereiste vrije-ruimte-voortzetting zijn niet aangetoond. Het Gaussiaanse startveld heeft een diffuse staart. Zijn daadwerkelijke materiële tube/framing en de koppeling met één lokale core moeten worden verantwoord.

## 4. Hessiaan van de voortgezette toestand

**COND.** Kies een geschikte lokale kaart $z$ op de isovorticale baan, met bekende nulrichtingen en een consistente behandeling van de rotatievoorwaarden. Schrijf de stationariteit als $D_z(E-U\cdot P)=0$ en de impulsvoorwaarde als $P(z)=P_{\rm doel}$. Op een gladde tak binnen dezelfde constraints levert de kettingregel $dE_\star=D_z E\,dz=U\cdot dP$. Dus $\nabla_P E_\star=U$. Voor $E_\star\in C^3$ en $P=U=0$ op het vertrekpunt
$$
E_\star(P)=E_0+\tfrac12P^\mathsf T H P+O(|P|^3),
\qquad H=\left.D_P U\right|_0=\nabla_P^2E_\star(0).
$$
$H$ heeft eenheid kg$^{-1}$. Als $H$ inverteerbaar is, is $M_I=H^{-1}=D_U P|_0$. Positieve eigenwaarden zijn een voorwaarde voor de inertiehypothese. Euler levert de positiviteit niet algemeen. $M_I$ geeft de respons op vertaling binnen dezelfde fysische toestand, met interne relaxatie volgens de stationariteitsvergelijking.

Met $B=D_zP|_0$ en $\mathcal L=D_z^2(E-U\cdot P)|_0$ geeft differentiatie bij de rustoplossing
$$
\begin{pmatrix}\mathcal L&-B^\ast\\B&0\end{pmatrix}
\binom{\delta z}{\delta U}=\binom0{\delta P}.
$$
Indien de gereduceerde operator continu inverteerbaar is in geschikte functieruimtes, en de gereduceerde oplossing lift tot de volledige Euler-vergelijking, geeft de impliciete-functiestelling een lokale branch. De onderste-uitvoer op de drie eenheidsimpulsen vormt $H$. Als ook $\mathcal L$ afzonderlijk inverteerbaar is op de geldige slice, dan $M_I=B\mathcal L^{-1}B^\ast$ en $H=(B\mathcal L^{-1}B^\ast)^{-1}$ wanneer die matrix regulier is. Op een fysisch geldige vaste-impulsslice kan de geborderde formulering geldig blijven zonder die extra aanname over $\mathcal L$.

Als vrije rotatievariaties tot de volledige isovorticale variatieruimte behoren, dan geldt $0=\delta_\theta(E-U\cdot P)=-U\cdot(\theta\times P)$. Daardoor is $U\times P=0$. Op een enkele $C^2$-energietak boven een volledige bol rond nul impliceert dit dat $E_\star$ constant is op impulssferen. In deze situatie is $H$ scalair en zijn de oneven energietermen nul. De gemengde stencils testen nog steeds de werkelijke branch, rang en symmetrie. De symmetrie op zichzelf levert geen gladde tak vanaf één vastgelegde rustoriëntatie. Als rotatievrijheidsgraden worden vastgehouden of extra fysische impulsen worden voorgeschreven, zijn die constraints en het volledige stationariteitsresidu bepalend. Een kunstmatig gemiddelde over oriëntaties beantwoordt een andere vraag.

## 5. Dimensieloze falsificatie en beslissing

**VAST (referentie-expansie).** De relativistische vergelijking, met uitsluitend $E_0$ en de vergelijkingssnelheid $c$, is $E_{\rm rel}=\sqrt{E_0^2+c^2|P|^2}$. De Hessiaan in rust is $(c^2/E_0)\mathbf1_3$. **HYP voor de Euler-kandidaat.** Toets $\mathcal K=(E_0/c^2)H$ aan $\mathbf1_3$ met $\varepsilon_K=\|\mathcal K-\mathbf1_3\|_2$. Gebruik de referentievergelijking alleen na het bepalen van $E_0$ en $H$ uit Euler.

Met $x=L\hat x$, $u=V\hat u$ en $t=(L/V)\hat t$ gelden $\omega=(V/L)\hat\omega$, $\Gamma=LV\hat\Gamma$ en $q=V^2\hat q$. Uit de integralen volgt $E_{\rm ref}=\rho_{\rm Eul}L^3V^2$ en $P_{\rm ref}=\rho_{\rm Eul}L^3V$. Daarmee
$$
H=\frac{\hat H}{\rho_{\rm Eul}L^3},
\qquad
\mathcal K=\left(\frac{V}{c}\right)^2\hat E_0\hat H .
$$
Voor $\rho_{\rm Eul}\mapsto\lambda\rho_{\rm Eul}$ met meeschalende druk en identieke kinematica gelden $E,P,M_I\propto\lambda$, $H\propto\lambda^{-1}$ en blijft $\mathcal K$ gelijk. Een loutere verandering van lengte-eenheid verandert $\mathcal K$ evenmin. Dat argument vervalt als een gekalibreerde lengte een fysische verhouding verandert, zoals $a_{\rm core}/L$. Bij de expliciet conditionele keuze $V=v_*=\alpha c/2$ ligt de prefactor rond $1.33128\times10^{-5}$. Dan vereist de identiteit $\hat E_0\hat H\approx7.51155\times10^4\,\mathbf1_3$. Euler bevat $c$ niet. De ongenormaliseerde Euler-uitkomst $Q=\hat E_0\hat H$ en de conditionele uitkomst bij een vooraf vastgelegde $V/c$ beantwoorden onderscheiden vragen. $V/c$ achteraf afleiden uit $Q$ zou kalibratie zijn.

**D1-readiness: BLOCKED.** Het functionaal, de vertalingsgenerator en de conditionele Hessiaan zijn afgeleid. Voor voortzetting ontbreekt een fysiek, gelokaliseerd rustveld met $P=U=0$ op de bedoelde baan en bewijs van een bruikbare driedimensionale tak. De analytische impulsdiagnose verwerpt rust van de ongewijzigde vrije-ruimte lift. Zij geeft geen K-uitkomst en beslist niet over het bestaan van iedere finite-core trefoil-rusttak. [FALSIFIER_SPEC.md](FALSIFIER_SPEC.md) legt de voorgestelde uitvoeringsgates vast.
