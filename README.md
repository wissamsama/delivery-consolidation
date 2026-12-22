# Delivery consolidation

Team project at ESIGELEC. Suppliers deliver materials to several plants, often in partly empty trucks. From the delivery schedule released by the plants, this application chooses for each supplier–plant couple a **delivery profile** (fixed weekdays), groups the needs into **trucks**, spreads the deliveries over the week for each plant and **prices the savings** against the current situation — never delivering late and never overloading a truck.

It comes with a web interface, an API and a command-line runner.

> The case data (released schedule, distances, carrier rate sheet) and the course material are **not included** in this repository.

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

```mermaid
flowchart LR
    S(("start")) --> D1["departure 1"]
    D1 --> D2["departure 2"] --> D3["departure 3"] --> D4["departure 4"] --> E(("end"))
    D1 -.-> D3
    D2 -.-> D4
    D1 -.-> D4
    D3 -.-> E
```

An edge *i → j* means: leave on day *i* with every need due between day *i* and day *j*. Its weight is the cost of that departure — the needs are packed line by line into trucks and each truck is priced from the distance × weight grid. An edge is forbidden if it would deliver a need more than 7 days early. The graph is acyclic (edges only go forward in time), so the **cheapest plan is a shortest path**, found exactly by dynamic programming — the same structure as dynamic lot sizing with demand time windows. Criteria are compared in order (trucks over capacity, cost, number of trucks, days of advance). When the best path does not respect the "same weekdays every week" rule, a second pass extends each node with the days already used and the busiest week.

### All couples of a plant: smoothing

Each couple keeps a few candidate plans. For each plant, an **integer linear programme** (SciPy / HiGHS) picks one plan per couple so that deliveries are spread over the week, without increasing the cost — or within an extra-cost budget set by the user.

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
