# Flower Delivery KBS — Rule-Based A* Search with Experta

A Knowledge-Based System (KBS) project that models a flower delivery robot as a rule-based search problem.
The system uses **Python** and the **Experta** rule engine to represent facts, rules, constraints, search states, and path planning behavior.

The main goal is to find an optimal or near-optimal delivery plan for a robot that transports flower bouquets from a central warehouse to multiple pavilions in a grid-based exhibition area.

---

## Table of Contents

* [Project Overview](#project-overview)
* [Problem Description](#problem-description)
* [Why Rule-Based Search?](#why-rule-based-search)
* [Core Features](#core-features)
* [Search Strategy](#search-strategy)
* [Knowledge Representation](#knowledge-representation)
* [Loading and Unloading Constraints](#loading-and-unloading-constraints)
* [Heuristic Design](#heuristic-design)
* [Project Structure](#project-structure)
* [How to Run](#how-to-run)
* [Example Scenario](#example-scenario)
* [Output](#output)
* [Design Benefits](#design-benefits)
* [Limitations](#limitations)
* [Rule Engine Agenda](#rule-engine-agenda-vs-a-frontier)
* [Educational Value](#educational-value)

---

## Project Overview

This project solves a logistics planning problem using a **rule-based expert system**.

A robot moves inside a rectangular grid representing a flower exhibition. The exhibition contains:

* A central **warehouse**
* Multiple **pavilions**
* Different types of flowers
* Bouquet requirements for each pavilion
* A robot with limited carrying capacity

The robot must deliver all required bouquets from the warehouse to the pavilions while respecting loading, unloading, capacity, and movement constraints.

Instead of writing a direct procedural algorithm using nested `if/else` statements, the system models the problem using:

* `Facts`
* `Rules`
* Search states
* Constraint rules
* A* priority logic
* Heuristic estimation

---

## Problem Description

The exhibition is represented as a grid of size `width × height`.

The robot can move in four directions:

* Up
* Down
* Left
* Right

Each movement has a cost of `1`.

The robot starts at a given position and must deliver bouquets from the warehouse to all pavilions.

Each pavilion has:

* A position inside the grid
* A flower type
* Required bouquet colors and quantities

The goal state is reached when:

1. All pavilion requirements are satisfied.
2. The robot carries no remaining bouquets.

---

## Why Rule-Based Search?

This project is designed for a Knowledge-Based Systems course, where the main objective is to model problem-solving behavior through rules rather than direct procedural control.

A rule-based approach is useful because it separates:

* Domain knowledge
* Search control
* Constraints
* State generation
* Goal checking
* Explanation and traceability

This makes the reasoning process more transparent and easier to analyze.

Instead of hard-coding one fixed path-planning algorithm, the system represents knowledge in the form:

```text
IF conditions are satisfied
THEN generate a new state / reject a state / select a node / detect a goal
```

---

## Core Features

* Grid-based robot movement
* Warehouse-based loading
* Pavilion-based unloading
* Support for multiple flower types and colors
* Robot maximum load constraint
* Rule-based state generation
* Rule-based constraint validation
* A* search control
* Heuristic scoring
* Duplicate-state detection
* Search tree tracking
* Solution path reconstruction
* Debug-friendly rule execution

---

## Search Strategy

The problem is modeled as a state-space search problem.

Each search node contains:

* Robot position
* Robot load
* Remaining pavilion needs
* Path cost `g(n)`
* Heuristic value `h(n)`
* Evaluation value `f(n) = g(n) + h(n)`
* Parent node
* Action that generated the node

The system expands nodes according to an A*-style strategy.

```text
f(n) = g(n) + h(n)
```

Where:

* `g(n)` is the actual cost from the initial state to the current state.
* `h(n)` is an estimated remaining cost to reach the goal.
* `f(n)` is used to prioritize search nodes.

---

## Knowledge Representation

The system uses atomic facts to represent the search state.

Instead of storing the whole state as one large dictionary or object, the state is decomposed into smaller facts.

Examples:

```python
SearchNode(...)
NodePosition(...)
NodeLoad(...)
NodeRemainingNeed(...)
OpenNode(...)
ClosedNode(...)
GoalFound(...)
```

This design allows the inference engine to match and reason over individual parts of the state.

For example:

```text
NodePosition represents where the robot is.
NodeLoad represents one bouquet group carried by the robot.
NodeRemainingNeed represents one unsatisfied pavilion requirement.
```

This makes the system closer to a real production-rule system.

---

## Loading and Unloading Constraints

### Loading

The robot can load bouquets only at the warehouse.

A loading operation is legal if it satisfies one of the following rules:

1. The robot loads bouquets of the same flower type with possibly different colors.
2. The robot loads bouquets of the same color with possibly different flower types.

The robot may not load an invalid mixture of multiple flower types and multiple colors at the same time.

The total number of loaded bouquets must not exceed the maximum load.

---

### Unloading

The robot can unload bouquets only when it is at a pavilion.

A bouquet can be unloaded only if:

* The flower type matches the pavilion type.
* The color is required by the pavilion.
* The robot carries at least the required quantity.

The unloading action has a cost of `1`.

---

## Heuristic Design

The heuristic is designed as a combination of multiple lower-bound estimates:

```text
h(n) = h_move(n) + h_load(n) + h_unload(n)
```

Where:

* `h_move(n)` estimates the minimum remaining movement cost.
* `h_load(n)` estimates the minimum number of remaining loading operations.
* `h_unload(n)` estimates the minimum number of remaining unloading operations.

This gives the search process a more informed direction compared to using `h(n) = 0`.

A simpler version can also use `h(n) = 0`, which turns A* into Uniform-Cost Search while preserving optimality.

---

## Project Structure

```text
flower_delivery_kbs/
│
├── facts.py
├── engine.py
├── main.py
└── README.md
```

### `facts.py`

Contains all fact definitions used by the rule engine.

Examples:

```python
SearchNode
NodePosition
NodeLoad
NodeRemainingNeed
OpenNode
GoalFound
CandidateNode
CandidateRejected
```

### `engine.py`

Contains the main `FlowerDeliveryEngine` class and all production rules.

It includes:

* Initialization rules
* Movement rules
* Loading rules
* Unloading rules
* Goal detection
* A* node selection
* Heuristic calculation
* Duplicate-state control
* Solution reconstruction

### `main.py`

Runs the rule engine.

---

## How to Run

### 1. Install dependencies

```bash
pip install experta
```

Depending on your Python version, Experta may require compatibility handling for `collections.Mapping`.
The project may include a small compatibility patch for newer Python versions.

---

### 2. Run the project

```bash
python main.py
```

---

## Example Scenario

A sample scenario may include:

* A grid of size `4 × 4` or `6 × 6`
* One warehouse
* Multiple pavilions
* Several bouquet requirements

Example:

```text
Warehouse: (0, 0)

Pavilion P1:
  Flower type: Rose
  Position: (2, 1)
  Needs:
    Red × 2
    White × 1

Pavilion P2:
  Flower type: Tulip
  Position: (3, 3)
  Needs:
    Red × 1
    Yellow × 2
```

The robot starts at an initial position and must generate a valid delivery plan.

---

## Output

The system prints the selected nodes, generated actions, and final solution path.

Example output structure:

```text
[A* SELECT] N0
[GEN MOVE] N0 --MOVE_RIGHT--> N1
[PROMOTE] N1
[OPEN] N1
...
[GOAL FOUND] N42

========== SOLUTION PATH ==========
0. Start at the initial robot position
1. Move right to (1,0)
2. Load bouquets according to plan L1
3. Move down to (1,1)
4. Unload bouquets at pavilion P1
...

========== RESULT ==========
Goal node: N42
Total cost: 16
Number of actions: 16
```

---

## Design Benefits

This project demonstrates several important concepts in Knowledge-Based Systems and Artificial Intelligence:

### 1. Declarative Problem Solving

The system describes what conditions must be satisfied rather than hard-coding one procedural path.

### 2. Separation of Knowledge and Control

Domain knowledge is represented separately from search control.

### 3. Explainable Reasoning

Because decisions are triggered by rules, it is easier to inspect why a state was generated, rejected, or selected.

### 4. Constraint-Based Search

Invalid states can be rejected through explicit rules.

### 5. A* Search Integration

The project shows how classical AI search can be combined with a production-rule system.

### 6. Extensibility

New constraints, flower types, loading policies, or movement rules can be added by introducing new facts and rules.

---

## Limitations

This implementation is designed primarily for educational purposes.

Some limitations include:

* Large grids may generate many search states.
* Complex loading combinations can increase branching.
* Some pruning strategies may be needed for larger scenarios.
* The rule engine agenda and the A* open list are conceptually different.
* Highly optimized pathfinding would usually require a lower-level priority queue implementation.

---

## Rule Engine Agenda vs A* Frontier

An important design point is the difference between:

```text
Rule engine agenda
```

and

```text
A* search frontier
```

The rule engine agenda controls which rule activation fires next.

A* controls which search state should be expanded next.

This project models A* at the search-state level using explicit facts such as:

```python
OpenNode
SearchNode
ActiveNode
```

This keeps the reasoning process visible and explainable.

---

## Educational Value

This project is useful for understanding:

* Knowledge-Based Systems
* Expert systems
* Production rules
* State-space search
* A* search
* Constraint handling
* Heuristic design
* Rule agenda behavior
* Search tree construction

It demonstrates how symbolic AI techniques can be used to solve a structured planning problem in a transparent and explainable way.

---

## License

This project is intended for academic and educational use.
