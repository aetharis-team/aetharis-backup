# Aetharis

Modular space operations platform for orbital analysis, anomaly detection,
and launch risk assessment.

## Overview

Aetharis provides a unified interface for space operations tasks:

- **Cosmic Queries** -- Natural language queries against orbital databases with
  AI-assisted anomaly detection
- **Discovery Engine** -- Automated scanning of orbital catalogs using
  configurable detection rules and points of interest tracking
- **Launch Risk** -- Launch risk assessment with collision probability calculation
  and orbital conjunction analysis
- **Globe 3D** -- Interactive 3D globe visualization of satellites, orbits,
  and space events using CesiumJS
- **Formulas** -- Cross-module mathematical formula system with user-defined
  overrides for risk calculations and scoring

## Architecture

- **Backend**: Python/FastAPI REST API with PostgreSQL and Redis
- **Frontend**: React + TypeScript + Tailwind CSS + TanStack Query
- **Visualization**: CesiumJS/Resium for 3D globe rendering

## Quick Links

- [Installation](getting-started/installation.md)
- [Quick Start](getting-started/quickstart.md)
- [API Reference](api/endpoints.md)
- [Contributing](developer/contributing.md)
- [GitHub Repository](https://github.com/aetharis-team/aetharis)
