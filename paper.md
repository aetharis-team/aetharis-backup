---
title: "Aetharis: A Modular Platform for Space Operations and Orbital Analysis"
tags:
  - Python
  - TypeScript
  - space situational awareness
  - orbital mechanics
  - anomaly detection
  - launch risk assessment
  - satellite tracking
authors:
  - name: PLACEHOLDER
    # orcid: 0000-0000-0000-0000
    # affiliation: 1
# affiliations:
#   - name: PLACEHOLDER
#     index: 1
date: 2026-01-01
bibliography: paper.bib
---

# Summary

Aetharis is a modular, open-source platform for space operations that
integrates orbital analysis, anomaly detection, launch risk assessment,
and 3D satellite visualization into a unified web application.
Built on a Python/FastAPI backend and a React/TypeScript frontend,
Aetharis provides both a graphical interface and a REST API for
researchers, engineers, and students working with orbital data.

The platform aggregates data from public sources including CelesTrak [@celestrak]
and Space-Track.org [@spacetrack], and processes it through five specialized modules:
Cosmic Queries for natural language orbital database queries,
Discovery Engine for rule-based anomaly detection,
Launch Risk for collision probability assessment,
Globe 3D for CesiumJS-based satellite visualization,
and a cross-module Formula system for customizable mathematical models.

# Statement of Need

Space situational awareness (SSA) is a growing concern as the number of
tracked orbital objects exceeds 40,000 and continues to increase with
large constellation deployments [@ESA_SpaceDebris_2024].
Researchers and operators need tools that combine orbital data retrieval,
analysis, and visualization without requiring expertise in multiple
disconnected software systems.

Existing open-source tools typically address individual aspects of SSA:
orbital propagation libraries like `sgp4` [@vallado2006sgp4] and
`astropy` [@astropy2022] handle computation, while visualization tools
like Cesium [@cesium_ion] focus on rendering. However, no integrated
platform combines these capabilities with anomaly detection, risk
assessment, and a user-friendly web interface suitable for educational
and research contexts.

Aetharis fills this gap by providing a modular platform where each
capability is a self-contained module with its own backend logic and
frontend interface, connected through shared services for orbital
computation, data caching, and AI-assisted analysis.

# Software Design

## Architecture

Aetharis follows a layered architecture with strict separation of
concerns. The backend implements a 4-layer pattern per module:
HTTP routing, service orchestration, pure computation logic, and
data access. This design ensures that scientific computations are
isolated as pure, testable functions with no I/O dependencies.

The frontend mirrors this modularity with isolated modules that
follow a consistent api/keys/hooks pattern for data fetching,
ensuring predictable state management via TanStack Query.

## Modules

**Cosmic Queries** enables natural language queries against orbital
catalogs using LLM-assisted interpretation. Users can search across
multiple data sources, perform cross-catalog matching, and run
automated anomaly detection on query results.

**Discovery Engine** provides a rule-based scanning system where
users define detection criteria and scan orbital regions for
points of interest. Detected objects are tracked with configurable
status workflows.

**Launch Risk** assesses collision probability for planned launches
by aggregating orbital data from multiple sources and computing
conjunction analysis using SGP4 propagation [@vallado2006sgp4].

**Globe 3D** renders satellites, orbits, and ground tracks on an
interactive 3D globe using CesiumJS [@cesium_ion] via the Resium
React integration. It supports saved views and real-time object
tracking.

**Formulas** provides a cross-module mathematical expression system
evaluated in a sandboxed environment (asteval, [@asteval_2024]),
with versioning and per-user overrides for risk calculations and
scoring thresholds.

## Data Sources

Aetharis integrates with public orbital data providers:
CelesTrak [@celestrak] for Two-Line Element sets and General Perturbations data,
Space-Track.org [@spacetrack] for conjunction data messages,
and the CDS/VizieR [@vizier2000] astronomical catalogue service for cross-matching
orbital objects with observational data. A caching layer with configurable TTL
minimizes external API load while maintaining data freshness.

## Quality Assurance

The project maintains a comprehensive test suite with over 2,700
tests (1,862 backend unit/integration tests and 850+ frontend
tests), continuous integration with type checking (mypy, TypeScript),
linting (ruff), and automated security scanning.

# Research Impact Statement

Aetharis is designed for use in academic research and education in
space situational awareness. Its modular architecture allows
researchers to extend individual components (e.g., adding custom
detection rules or risk models) without modifying the core platform.
The formula system enables reproducible analysis by allowing users
to define and share mathematical models.

# AI Usage Disclosure

AI coding assistants were used during the development of Aetharis
for code generation, testing, debugging, and documentation.
All AI-generated code was reviewed and validated through the
project's automated test suite and manual review process.

# Acknowledgements

Aetharis relies on several open-source projects, notably
Astropy [@astropy2022], SGP4 [@vallado2006sgp4], FastAPI [@fastapi],
and CesiumJS [@cesium_ion]. The authors acknowledge the data providers
whose services make this platform possible: T.S. Kelso and CelesTrak [@celestrak],
the 18th Space Defense Squadron via Space-Track.org [@spacetrack],
and the CDS/VizieR team at Strasbourg Astronomical Data Centre [@vizier2000].

# References
