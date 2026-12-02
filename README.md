# PID-LAND RE Palette

## Representation Environment
#### _(A Seismological Implementation)_

<p align="center">
  <img src="images/PRISM_Context-Aware-RE.png" width="600">
</p>

A **PID-LAND Palette** defines how FAIR Digital Objects are represented within a specific scientific domain.

This repository provides the seismological Palette developed for the **PID-LAND Representation Engine (PRISM)**.

It contains the domain-specific components required to produce seismological representations: Hues, reusable Modules, schemas, configuration, and supporting utilities.

The Representation Engine provides the common execution model. The Palette supplies the scientific knowledge and the components needed to implement it.

---

## Architecture and Developer Guide

The seismological Palette is built upon **PRISM**, the PID-LAND Information Representation Engine.

PRISM defines the generic architecture and the development model shared by all Palettes.

For the architecture, component responsibilities, development conventions, and practical guidelines, refer to:

<p align="center">
  <a href="PRISM.md">
    <img src="images/PRISM.png" width="420">
  </a>
  <br>
  <b><a href="PRISM.md">PRISM — The FDO Representation Engine</a></b>
  <br>
  Architecture · Design Principles · Developer Guide
</p>

This README focuses on the concrete seismological implementation.

---

## 1. Repository Structure

The Palette is organized into a small number of functional areas.

```text
palette/
│
├── hues/          # Seismological representation workflows
├── modules/       # Reusable domain-specific components
├── schema/        # JSON Schema and SHACL resources
├── config/        # Palette configuration
├── utils/         # Supporting utility functions
└── README.md
```

| Directory | Responsibility |
|---|---|
| `hues/` | Implements the representation workflows available through the Palette. |
| `modules/` | Provides reusable domain and infrastructure operations. |
| `schema/` | Contains schemas used to validate requests and representations. |
| `config/` | Provides configuration required by the Palette. |
| `utils/` | Contains utility functions supporting the implementation. |

---

## 2. Implemented Representations

The seismological Palette provides representations of waveform FAIR Digital Objects.

| Representation | Purpose |
|---|---|
| **WF-Handle** | Structured metadata description of a waveform object. |
| **WF-Provenance** | Provenance information and relationships between object versions. |
| **Latest miniSEED** | Access to the latest waveform data. |
| **Historical miniSEED versions** | Access to specific historical versions of waveform data. |
| **WF-Search** | Spatial and temporal discovery of waveform data. |
| **WF-Select** | Waveform selection using seismological criteria. |
| **Documentation** | Documentation associated with the object. |
| **Citation** | Citation-oriented information for the object. |
| **RO-Crate** | Machine-actionable description of the object and its related resources. |

These representations expose different aspects of the same FAIR Digital Object through its persistent identifier.

---

## 3. Implemented Modules

The Palette includes reusable components for metadata access, provenance retrieval, waveform handling, and validation.

| Module | Responsibility |
|---|---|
| **Metadata** | Accesses and transforms WF-Handle metadata, supports metadata-related queries, and prepares metadata representations. |
| **Provenance** | Retrieves provenance and version information and prepares WF-Provenance representations. |
| **MSeed** | Resolves waveform files in the SDS archive, parses time ranges, and prepares file or stream results. |
| **Cutter** | Extracts waveform data over a specified time interval using ObsPy. |
| **Validator** | Validates JSON data against JSON Schema and JSON-LD data against SHACL constraints. |

Modules expose reusable operations that can be invoked by representation workflows.

For example, waveform extraction is provided by the `Cutter` module and used through `MSeed`. This keeps waveform processing separate from the representation workflow that requires it.

The configuration, resources, dependencies, and public interfaces of each Module are documented in its source code.

---

## 4. Schemas and Configuration

### Schemas

The Palette includes validation resources based on:

- **JSON Schema**
- **SHACL**

These resources define structural and semantic constraints for the supported representations. They are maintained separately from the Hues and Modules that use them.

### Configuration

The `config/` directory contains the configuration required by the seismological Palette, including information needed by its domain-specific components to access the resources and services used by the implementation.

The actual parameters and defaults are documented in the corresponding configuration files and component documentation.

---

## 5. Extending the Palette

The Palette can be extended by introducing new representations or reusable capabilities.

- A new representation is implemented as a **Hue**.
- A new reusable operation is implemented as a **Module**.

Before implementing a new capability, developers should check whether the required operations are already available through existing Modules.

For the complete development workflow, including standalone testing, the Module Template, component documentation conventions, and Hue responsibilities, refer to:

**[PRISM.md — The FDO Representation Engine](PRISM.md)**

---
## Installation and Deployment


For installation instructions, repository setup, Docker configuration and deployment procedures, see the [PID-LAND Installation and Deployment Guide](INSTALL.md).

---

The seismological Palette provides a concrete implementation of the PRISM model.

> **PRISM provides the common architecture.**
>
> **The Palette provides the domain-specific implementation.**