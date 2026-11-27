# PRISM
## The FDO Representation Engine

> **One FAIR Digital Object**
>
> Multiple coherent representations.

<p align="center">
  <img src="images/PRISM_ Context-Aware-RE.png">
</p>

---

# Part I — The PRISM Model

## 1. Why PRISM Exists

Traditional Persistent Identifier resolvers were primarily designed to resolve identifiers into resources.

```text
PID
 │
 ▼
URL
 │
 ▼
Resource
```

This approach has served the research community for decades.

Modern **FAIR Digital Objects (FDOs)**, however, expose much richer information than a single downloadable resource.

The same FAIR Digital Object may provide:

- metadata;
- provenance;
- multiple versions;
- data subsets;
- documentation;
- RO-Crates;
- citations;
- domain-specific representations.

Each of these exposes a different view of the same FAIR Digital Object.

The role of a modern resolver therefore extends beyond locating a resource.

Its role is to **materialize the most appropriate representation of a FAIR Digital Object** according to the client's context.

This is the purpose of PRISM.

---

## 2. From Resolution to Representation

PRISM extends traditional PID resolution into **representation-aware resolution**.

Instead of asking:

> Where is the resource?

clients ask:

> Which representation of this FAIR Digital Object do I need?

Traditional resolver:

```text
PID
 │
 ▼
Resource
```

PRISM:

```text
PID
 │
 ▼
FAIR Digital Object
 │
 ▼
Representation Engine
 │
 ├── Metadata
 ├── Provenance
 ├── Data
 ├── Citations
 ├── Documentation
 └── Domain-specific Representations
```

A single PID.

Multiple coherent representations.

One FAIR Digital Object.

---

## 3. Architectural Overview

PRISM intentionally separates **execution mechanics** from **representation knowledge**.

Execution is performed by the Representation Engine.

Representation knowledge is provided by the Palette.

```text
        Representation Engine
                 │
                 ▼
               PRISM
                 │
                 ▼
               Palette
                 │
          ┌──────┴──────┐
          │             │
         Hues         Modules
          │             │
          └──────┬──────┘
                 │
                 ▼
            Representation
```

The Representation Engine knows **how** to execute.

The Palette knows **which representations** exist for a particular scientific domain.

This separation allows new representations to be introduced without modifying the engine itself.

### 3.1 The Representation Engine

The Representation Engine is responsible for the execution mechanics required to materialize a representation.

Its responsibilities include:

- request dispatching;
- representation routing;
- Hue loading;
- workflow execution;
- configuration management;
- logging.

The engine remains independent of domain-specific logic.

It does not need to know how scientific metadata is structured, how provenance is generated, or how a particular dataset is assembled.

Its responsibility is to execute the workflow required to produce the requested representation.

Conceptually:

```text
HTTP Request
     │
     ▼
   PRISM
     │
     ▼
  Select Hue
     │
     ▼
  Execute Hue
     │
     ▼
Structured Result
     │
     ▼
 HTTP Handler
     │
     ▼
 HTTP Response
```

The engine provides the execution environment.

The domain-specific workflow is delegated to the selected Hue.

### 3.2 The Palette

A Palette defines the representation capabilities of a scientific domain.

It contains:

- Hues;
- Modules;
- Schemas;
- domain-specific configuration.

A Palette evolves independently from the Representation Engine.

Adding a new representation requires extending the Palette, not modifying the Representation Engine.

> **The Representation Engine executes.**
>
> **The Palette defines the representations.**

A Palette is the domain-specific environment through which PRISM becomes useful to a particular scientific community.

### 3.3 Hues

A Hue is responsible for producing one representation.

Typical examples include:

- metadata;
- provenance;
- data files and subsets;
- documentation;
- citations;
- query-derived datasets.

Every Hue implements a representation workflow.

A typical workflow involves:

```text
Parse Request
     │
     ▼
Validate Request
     │
     ▼
Retrieve Domain Information
     │
     ▼
Build Representation
     │
     ▼
Return Structured Result
```

Hues orchestrate the workflow.

Each Hue is independent of other Hues.

Infrastructure and reusable capabilities are delegated to Modules.

A Hue does not directly write HTTP responses. It returns a structured result that is interpreted by the HTTP Handler.

This keeps representation logic independent of the communication layer.

### 3.4 Modules

Modules provide reusable domain or infrastructure capabilities shared by Hues.

Typical responsibilities include:

- metadata access;
- provenance retrieval;
- archive loading;
- data slicing;
- format conversion;
- validation;
- RO-Crate generation.

Modules provide capabilities.

They do not define representation workflows.

A Module may be reused by multiple Hues.

> **Hues describe the workflow.**
>
> **Modules perform the work.**

### 3.5 HTTP Handler

The HTTP Handler is responsible for translating the structured result returned by a Hue into an HTTP response.

It separates HTTP-specific concerns from representation workflows.

The distinction is intentional:

- Hues determine what representation must be produced.
- Modules provide the operations required to produce it.
- The HTTP Handler delivers the result through the HTTP interface.

This allows representation workflows to remain independent of HTTP response handling.

---

## 4. The Representation Pipeline

Every representation request follows the same execution model.

```text
Client
  │
  ▼
Persistent Identifier
  │
  ▼
PRISM
  │
  ▼
Palette
  │
  ▼
Selected Hue
  │
  ▼
Modules
  │
  ▼
Structured Result
  │
  ▼
HTTP Handler
  │
  ▼
Client Response
```

Only the selected Hue and the operations it orchestrates change.

The Representation Engine remains the same.

This is the central architectural advantage of PRISM: new domain-specific representations can be introduced without extending the execution engine itself.

---

# Part II — The Development Model

## 5. Design Principles

PRISM follows a deliberately lightweight design philosophy.

The objective is not to introduce a general-purpose framework for every possible use case.

The objective is to make responsibilities explicit and keep the implementation understandable.

The main principles are:

| Principle | Meaning |
|---|---|
| One Hue, one representation | Each Hue has a clearly defined representation responsibility. |
| Hues orchestrate | Workflows belong to Hues, not to reusable Modules. |
| Modules provide capabilities | Reusable operations are implemented in Modules. |
| Explicit dependencies | Dependencies should be identifiable and understandable. |
| Structured results | Hues return structured results independently of HTTP delivery. |
| Keep the engine stable | New domain-specific representations should not require changes to the Representation Engine. |
| Generalize only when needed | Avoid introducing abstractions before actual reuse demonstrates their value. |
| Document responsibilities | Every component should explain its purpose, configuration, resources, and dependencies. |

A fundamental distinction guides the implementation:

**A Hue describes what must happen. A Module implements how a reusable operation is performed.**

This keeps workflows readable and prevents individual components from accumulating unrelated responsibilities.

### 5.1 Avoid Premature Abstraction

PRISM does not require every operation to become a generic abstraction.

A capability should be generalized when its reuse becomes evident.

The recommended approach is:

1. implement the required functionality;
2. identify repeated operations;
3. extract reusable capabilities into Modules;
4. keep representation-specific orchestration in Hues.

This avoids unnecessary complexity while allowing the architecture to evolve naturally.

### 5.2 Keep Domain Knowledge Outside the Engine

The Representation Engine should not contain scientific-domain-specific logic.

Domain knowledge belongs to the Palette.

This separation makes it possible to use the same execution model for different scientific domains, each with its own representations, Hues, Modules, schemas, and configuration.

---

## 6. Component Documentation Convention

PRISM promotes a consistent documentation structure for its Python components.

The purpose is to make each component understandable before its implementation needs to be inspected.

In particular, Modules should document their responsibilities and operational requirements through a standardized header.

The header is organized around the following sections.

### Module Description

Explains the purpose of the component and the responsibilities it implements.

It should describe what the component does, not simply repeat its name.

### Required Configuration

Lists the configuration parameters actually used by the component.

Defaults and optional parameters should be documented when applicable.

If a component accepts a configuration object but does not use it, this should be stated explicitly.

### Required Resources

Describes the external resources required for execution.

Examples include:

- schema files;
- archive structures;
- external files;
- other resources required by the implementation.

If no external resources are required, this should be stated.

### Required Dependencies

Lists the libraries and components required by the implementation.

Dependencies should reflect actual imports and runtime requirements, not possible future extensions.

### Additional Sections

Depending on the component, further sections may be useful, for example:

- MongoDB Collections;
- Public Interface;
- Development Workflow.

Only applicable sections should be included.

The documentation should remain concise and factual.

> **A component should explain itself before its implementation is read.**

This convention improves maintainability, makes dependencies explicit, and helps developers understand how components can be reused.

It also provides a consistent starting point for developers joining an existing project.

---

## 7. Developing a Module

Modules are the reusable building blocks of a Palette.

A Module should implement a clearly defined capability without taking responsibility for an entire representation workflow.

PRISM provides a Module Template as a starting point for developing new Modules.

The template illustrates the basic component structure:

- configuration;
- logger;
- optional dependencies;
- module implementation;
- standalone testing support.

The general initialization pattern is:

```python
Module(config, log, **dependencies)
```

The actual implementation should follow the requirements of the Module being developed.

### 7.1 Recommended Development Workflow

The recommended approach is to develop and test a Module independently before integrating it into the Palette.

```text
Start from Module Template
          │
          ▼
Create a Temporary Development Script
          │
          ▼
Implement the Module
          │
          ▼
Configure Dependencies
          │
          ▼
Test Independently
          │
          ▼
Move the Final Module
          │
          ▼
Integrate into the Palette
```

The development process is intentionally separated from the final application structure.

#### Step 1 — Start from the Template

Use the Module Template as the starting point.

It provides the basic structure and demonstrates how configuration, logging, and dependencies can be passed to a Module.

#### Step 2 — Develop Independently

Create a temporary development script.

Implement the Module in this environment, adapting the template to the required functionality.

This allows the developer to work on the component without requiring the complete application to be running.

#### Step 3 — Configure the Module

Provide the configuration and dependencies required by the implementation.

The template demonstrates how dependencies can be passed explicitly during initialization.

#### Step 4 — Test Independently

Use the standalone test harness to exercise the Module.

The test environment can provide:

- a test configuration;
- a test logger;
- required dependencies;
- a simple execution entry point.

The objective is to verify the component independently before introducing application-level integration.

#### Step 5 — Integrate the Final Module

Once the implementation has been tested, transfer the final Module implementation into the appropriate Palette.

The temporary development harness is not part of the final Module.

Only the component itself should be integrated.

The test logger, test configuration, command-line interface, and standalone execution code remain development tools.

### 7.2 Dependency Handling

Dependencies should be explicit and limited to what the Module actually needs.

The template demonstrates dependency injection through initialization parameters.

This allows a Module to receive the components required for its operation without embedding unnecessary assumptions about the application environment.

The exact dependency strategy may depend on the implementation.

The important point is to keep the Module's requirements visible and understandable.

### 7.3 Module Responsibilities

A Module should:

- implement a specific reusable capability;
- expose a clear interface;
- document its configuration and dependencies;
- avoid taking responsibility for complete representation workflows;
- remain independent of HTTP response delivery.

A Module may be used by one or more Hues.

Its reuse should emerge from actual requirements rather than from premature generalization.

---

## 8. Developing a Hue

A Hue implements one representation workflow.

Unlike a Module, it is responsible for coordinating the operations required to produce a complete representation.

Developing a new Hue therefore starts with the representation itself.

### 8.1 Recommended Development Workflow

```text
Identify the Representation
          │
          ▼
Define the Workflow
          │
          ▼
Identify Required Modules
          │
          ▼
Implement the Hue
          │
          ▼
Return a Structured Result
          │
          ▼
Make the Hue Available in the Palette
```

#### Step 1 — Identify the Representation

Define precisely which representation the Hue is responsible for producing.

Examples include metadata, provenance, data, documentation, or a query-derived dataset.

A Hue should have one clearly identifiable representation responsibility.

#### Step 2 — Define the Workflow

Identify the operations required to produce the representation.

A typical workflow may involve:

- parsing the request;
- validating the input;
- retrieving the required information;
- invoking one or more Modules;
- preparing the representation;
- returning the result.

#### Step 3 — Reuse Existing Modules

Before implementing a new operation, check whether an existing Module already provides the required capability.

Reuse should reduce duplicated functionality and keep Hues focused on orchestration.

#### Step 4 — Implement the Hue

Implement the representation workflow using the capabilities provided by the Palette.

The Hue should remain independent of other Hues.

#### Step 5 — Return a Structured Result

A Hue returns a structured result describing the outcome of the workflow.

It must not directly write the HTTP response.

The HTTP Handler is responsible for interpreting the result and delivering the corresponding response.

#### Step 6 — Make the Hue Available

Make the new Hue available through the Palette so that PRISM can route the corresponding request to it.

The Representation Engine itself does not need to be modified to introduce a new domain-specific representation.

### 8.2 Hue Responsibilities

A Hue should:

- implement one representation workflow;
- coordinate the required operations;
- use Modules for reusable capabilities;
- keep domain-specific logic within the Palette;
- return a structured result;
- avoid direct HTTP response handling.

A Hue should not become a general-purpose container for unrelated operations.

---

## 9. Extending PRISM

Adding new representations does not require modifications to the Representation Engine.

The recommended workflow is intentionally simple.

```text
Identify a New Representation
             │
             ▼
          Create Hue
             │
             ▼
       Implement Workflow
             │
             ▼
         Reuse Modules
             │
             ▼
      Make Hue Available
             │
             ▼
    Representation Available
```

If a new reusable capability is required, it can be implemented as a Module and used by the relevant Hue.

The engine remains stable.

Only the Palette evolves.

---

# Part III — Developer Guide

## 10. Working with the Palette

The Palette is the natural starting point for developers who want to extend PRISM.

It contains the domain-specific components required to implement representations.

When studying an existing Palette, the recommended approach is:

1. identify the available Hues;
2. understand which representation each Hue produces;
3. inspect the Modules used by each Hue;
4. review the configuration and schemas;
5. follow the execution workflow from the selected Hue to its Modules.

This provides a practical understanding of how the representation is assembled without requiring an immediate understanding of the entire Representation Engine.

A useful way to explore an existing implementation is to start from a representation and follow its dependencies.

In other words:

**Start from the Hue. Follow the Modules. Understand the workflow.**

---

## 11. Developer Checklist

The following checklist summarizes the main considerations when developing or extending a Palette.

### Before Implementing a Module

- [ ] Identify the specific capability to implement.
- [ ] Check whether an existing Module already provides it.
- [ ] Start from the Module Template.
- [ ] Identify required configuration parameters.
- [ ] Identify required external resources.
- [ ] Identify actual dependencies.
- [ ] Document the component using the standard header.

### Before Integrating a Module

- [ ] Test the Module independently.
- [ ] Verify its public interface.
- [ ] Check its configuration and dependencies.
- [ ] Remove development-only code from the final implementation.
- [ ] Transfer only the final Module implementation into the Palette.

### Before Implementing a Hue

- [ ] Identify the representation to produce.
- [ ] Define the required workflow.
- [ ] Identify the Modules needed.
- [ ] Reuse existing capabilities where possible.
- [ ] Keep the Hue focused on one representation.
- [ ] Return a structured result.
- [ ] Keep HTTP response handling outside the Hue.

### Before Extending a Palette

- [ ] Verify that the new representation belongs in the Palette.
- [ ] Implement the required Hue.
- [ ] Add or reuse the necessary Modules.
- [ ] Provide the required configuration and schemas.
- [ ] Make the Hue available to PRISM.
- [ ] Verify that the Representation Engine can execute the new workflow.

---

## 12. Looking Forward

The architecture supports the introduction of additional representations through the Palette.

Future Hues may introduce:

- GeoJSON;
- EPOS DCAT-AP;
- NetCDF;
- HTML;
- PNG previews;
- AI-generated summaries;
- domain-specific visualizations;
- other scientific representations.

These are possible extensions, not requirements of the Representation Engine.

The architecture is designed to accommodate them without requiring changes to its execution model.

The Representation Engine remains unchanged.

Only the Palette grows.

---

## 13. Final Principle

FAIR Digital Objects are intended to remain persistent while technologies continue to evolve.

PRISM embraces this principle by separating a FAIR Digital Object from the technologies used to represent it.

It also applies the same philosophy to software development: clear responsibilities, reusable capabilities, explicit dependencies, and minimal complexity.

> **Technology changes.**
>
> **Information continues the journey.**

---

**PRISM — The FDO Representation Engine**

**One FAIR Digital Object. Multiple coherent representations.**