# Delivery consolidation

Team project at ESIGELEC. Suppliers deliver materials to several plants, often in partly empty trucks. From the delivery schedule released by the plants, this application chooses for each supplier–plant couple a **delivery profile** (fixed weekdays), groups the needs into **trucks**, spreads the deliveries over the week for each plant and **prices the savings** against the current situation — never delivering late and never overloading a truck.

It comes with a web interface, an API and a command-line runner.

> The case data (released schedule, distances, carrier rate sheet) and the course material are **not included** in this repository.

<p align="center">
  <img src="docs/animations/consolidation.gif" width="85%" alt="Six partly empty trucks, one per due date, consolidated into three trucks on the planned departure days">
</p>
<p align="center"><sub>The idea in one picture: the same needs, delivered up to 7 days early on fixed weekdays, fill fewer trucks. Small made-up example, not case data.</sub></p>

## How the planner works

```mermaid
flowchart LR
    A["Inputs<br/>released schedule · distances · carrier rate sheet (PDF)"] --> B["Preparation<br/>data-quality rules, imputation of missing loads"]
    B --> C["For each couple × set of weekdays<br/>shortest path in a DAG<br/>(dynamic programming, exact)"]
    C --> D["Candidate plans<br/>+ local improvement"]
    D --> E["Profile of each couple<br/>(cheapest candidate)"]
    E --> F["Smoothing per plant<br/>integer linear programme (HiGHS)"]
    F --> G["Outputs<br/>profiles · trucks · savings<br/>+ automatic rule checks"]
```

### One couple: a shortest path in a directed acyclic graph

A truck never mixes two couples, so without smoothing every couple can be planned on its own (and in parallel). For a couple and a candidate set of weekdays, the **nodes** are the possible departure days, in date order. Because a delivery covers the needs up to the next delivery (excluded), a plan is fully defined by its departure days, and its cost is a sum over consecutive departures:

<p align="center">
  <img src="docs/animations/shortest_path.gif" width="90%" alt="Dynamic programming over the departure days of one couple: candidate edges are evaluated node by node, edges needing more than 7 days of advance are rejected, and the shortest path is traced back">
</p>
<p align="center"><sub>The recurrence below, run on a small made-up example: each node gets its best cost F, then the shortest path is traced back from the end.</sub></p>

**Notation.** For one couple, each need $n$ has a due date $t_n$, a weight $w_n$ and a volume $v_n$; the supplier is at distance $\delta$. For a candidate set of weekdays $D$, the possible departure dates are $d_1 < d_2 < \dots < d_m$ (the days of $D$ from the start of the plan to the last need, a public holiday being moved to the previous working day). Set $d_{m+1} = +\infty$.

**Edges.** An edge $i \to j$ ($i < j \le m+1$) means: leave on $d_i$ with the needs

```math
S(i,j) = \{\, n : d_i \le t_n < d_j \,\}.
```

It exists only if $S(i,j) \neq \emptyset$ and no need leaves more than $A = 7$ days early:

```math
\max_{n \in S(i,j)} \,(t_n - d_i) \le A .
```

Its weight is a vector compared in lexicographic order,

```math
c(i,j) = \Big(\, o(i,j),\ \ \sum_{b \in P(S(i,j))} \pi\Big(\delta, \sum_{n \in b} w_n\Big),\ \ |P(S(i,j))|,\ \ \sum_{n \in S(i,j)} (t_n - d_i) \Big),
```

where $P(S)$ packs the lines of $S$ into trucks of capacity $W$ kg and $V$ m³, $\pi(\delta, \cdot)$ is the price of one truck read from the carrier's distance × weight grid (times its margin and diesel surcharge), and $o$ flags a departure whose measured loads (imputed lines excluded) need more than one truck — compared first only if the user asks to add delivery days rather than trucks; the last two terms are the number of trucks and the days of advance.

**Recurrence.** Writing $\oplus$ for the component-wise sum and taking minima in lexicographic order,

```math
F(j) = \min_{\substack{i < j \\ (i \to j)\ \text{exists}}} \big( F(i) \oplus c(i,j) \big), \qquad
F(j) = 0 \ \text{ if } d_j \le \min_n t_n, \qquad
F^\star = \min_{i} \big( F(i) \oplus c(i, m{+}1) \big).
```

The graph is acyclic (edges only go forward in time), so $F^\star$ is the **cost of the best plan, a shortest path**, computed exactly in $O(m^2)$ edge evaluations — the structure of dynamic lot sizing with demand time windows. The early-delivery condition is monotone in $i$: once an edge into $j$ is forbidden, every edge from an earlier departure is too, which cuts the inner loop.

**Same weekdays every week.** When the best path does not use every day of $D$, or never reaches $|D|$ departures in one week, a second pass runs the same recurrence on an extended state $(j, \text{days used}, \text{busiest week reached}, \text{week}, \text{count})$ and keeps only the paths that use every day of $D$ and fill $|D|$ departures in at least one week.

### All couples of a plant: smoothing

<p align="center">
  <img src="docs/animations/smoothing.gif" width="85%" alt="One plant over one week: couples switch to equal-cost profiles as the daily limit tightens, and the busiest day drops from five trucks to two">
</p>
<p align="center"><sub>Tightening the limit on the busiest day while every couple keeps a plan of equal cost (small made-up example, one week; the real indicator below also counts the peak of each week).</sub></p>

Each couple $k$ of a plant keeps its candidate plans $q \in Q_k$ with the profile chosen above. Plan $q$ costs $c_{kq}$ and receives $\tau_{kq}(d)$ trucks on date $d$. With binary variables $x_{kq}$ (plan $q$ chosen for couple $k$), the peak $y_w$ of each week $w$ and the peak $z$ of the period, the **integer linear programme** solved with SciPy / HiGHS is

```math
\begin{aligned}
\min_{x,\,y,\,z}\quad & \sum_{k}\sum_{q \in Q_k} c_{kq}\, x_{kq} \\
\text{s.t.}\quad & \sum_{q \in Q_k} x_{kq} = 1 && \forall k \\
& \sum_{k}\sum_{q \in Q_k} \tau_{kq}(d)\, x_{kq} \le y_{w(d)} && \forall d \\
& y_w \le z && \forall w \\
& \sum_{w} y_w + z \le L \\
& x_{kq} \in \{0,1\},\quad y_w,\, z \ge 0 .
\end{aligned}
```

The left-hand side of the last constraint is the plant's **smoothing indicator** $I$: the busiest day of each week, summed over the weeks, plus the busiest day of the whole period. Solving first without it, then with $L = I^{(t)} - 1$ until the problem becomes infeasible or the cost exceeds the budget, gives the **exact cost / smoothing frontier** of the plant: for every level of $I$, the cheapest choice of one plan per couple. The plants are independent, so their frontiers are computed in parallel; the extra-cost budget $\beta\, C_0$ ($C_0$ the cost before smoothing) is then shared between plants by merging their Pareto frontiers and keeping the combination with the lowest $\sum I$, then the lowest cost, among those with total cost at most $(1+\beta)\, C_0$. With $\beta = 0$ the planner only spreads deliveries among plans of equal cost.

## Running it

Requirements: [uv](https://docs.astral.sh/uv/), which installs Python 3.14 itself.

```bash
uv sync

# One run from the command line
uv run main.py run --schedule <released_schedule.csv> --distances <distances.csv> --rate-sheet <rate_sheet.pdf>

# Web interface on http://127.0.0.1:8000, API under /api (interactive documentation on /docs)
uv run main.py serve

# With Docker
docker compose up --build
```

### Inputs

| File | Content |
| :--- | :--- |
| released schedule (CSV) | one row per need: `date`, `supplier_id`, `material`, `plant`, `unloading_point`, `schedule_quantity`, `weight`, `volume` |
| distances (CSV) | `supplier_id`, `distance` (km) |
| rate sheet (PDF) | the carrier's grid as sent: price per distance and weight band, margin, diesel surcharge, validity date — read from the PDF by word positions |

The run settings (objective, smoothing budget, early-delivery window, allowed profiles…) are in `PlannerConfig` and can be changed from the interface; margin and surcharge always come from the rate sheet.

## Repository

```
main.py                                  command line: run, serve
docs/animations/                         README animations and the script that draws them
src/delivery_schedule_optimization/
  io/            reading the inputs (CSV, rate sheet PDF)
  preparation/   data-quality rules and imputation
  baseline/      cost of the current deliveries
  engine/        graph.py (shortest path), smoothing.py (integer programme), loading, candidates
  pricing/       truck price from the grid
  validation/    automatic checks of every business rule on the result
  reporting/     output tables and dashboard data
  api/, web/     FastAPI service and web interface
  storage/       stored runs
tests/unit/      unit tests that run without the case data
```

The integration and regression tests of the team need the case data and are not included.

## Team

Built by a team of six ESIGELEC students: [@exauceh](https://github.com/exauceh), [@gilbertTOBOSSI](https://github.com/gilbertTOBOSSI), [@JARESIDENN](https://github.com/JARESIDENN), [@Arianne229](https://github.com/Arianne229), [@NB-Lesly](https://github.com/NB-Lesly) and [Wissam Abdelwahed](https://github.com/wissamsama). The original repository is [exauceh/delivery_schedule_optimization](https://github.com/exauceh/delivery_schedule_optimization).

**My contribution (Wissam Abdelwahed):** the measurement of the current situation with its two imputation variants (milestone 2), the planning engine — shortest path over the departure days and integer-programming smoothing — that the team then split into the `engine/` package (milestone 3), the reliability tests (milestone 4), and the *Tests & quality* and *detailed analyses* tabs of the web interface.

<details>
<summary>🇫🇷 En français</summary>

Projet d'équipe à l'ESIGELEC. À partir du planning publié par les usines, l'application choisit pour chaque couple fournisseur–usine un **profil de livraison** (des jours fixes), regroupe les besoins dans des **camions**, répartit les livraisons sur la semaine pour chaque usine et **chiffre les économies** par rapport à la situation actuelle, sans livrer en retard ni surcharger un camion. Elle comprend une interface web, une API et une commande en ligne.

**Le moteur.** Pour chaque couple et chaque ensemble de jours, les nœuds d'un **graphe orienté acyclique** sont les jours de départ possibles ; un arc *i → j* signifie « partir le jour *i* avec tous les besoins dus jusqu'au jour *j* », et son poids est le coût de ce départ (chargement des camions et prix de la grille). Le meilleur plan est un **plus court chemin**, trouvé de façon exacte par programmation dynamique. Les plans des couples d'une même usine sont ensuite choisis ensemble par **programmation linéaire en nombres entiers** (HiGHS) pour lisser les jours de livraison.

Les données du cas et les supports de cours ne sont pas inclus.

**Ma contribution :** la mesure de la situation actuelle et ses deux variantes d'imputation, le moteur de planification (plus court chemin et lissage par programmation linéaire), repris ensuite par l'équipe dans le paquet `engine/`, les tests de fiabilisation, et les onglets *Tests & qualité* et *analyses détaillées* de l'interface.

</details>
