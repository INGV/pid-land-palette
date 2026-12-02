# PID-LAND — Installation and Deployment Guide

## 1. Introduction

This document describes how to install and deploy PID-LAND using Docker and Docker Compose.

PID-LAND is organized around two independent repositories:

- **PID-LAND**: contains the core implementation, including PRISM, the generic FDO Representation Engine.
- **PID-LAND Palette**: contains the domain-specific implementation, including Hues, Modules, schemas and configuration.

The two repositories are mounted into the same Docker container at runtime. This separation allows the core Representation Engine and the domain-specific Palette to evolve independently.

The installation procedure described here provides a reference deployment that can be adapted to different environments.

## 2. Prerequisites

The host system must provide:

- Linux operating system.
- Git.
- Docker Engine.
- Docker Compose v2 plugin.

The installation also requires sufficient permissions to run Docker commands and create the directories used for persistent data and logs.

## 3. Installation Layout

The following directory layout is used as a reference:

```text
pid-land-deployment/
│
├── pid-land/                       # PID-LAND repository
│   ├── build/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── docker-compose-land.yaml
│   │   └── nginx.conf
│   ├── core/                       # PRISM implementation
│   └── pid_land.py
│
├── pid-land-palette/               # Palette repository
│   ├── config/
│   ├── hues/
│   ├── modules/
│   └── schemas/
│
└── data/
    ├── log/
    ├── trust/
    └── version/
```

The directory names shown above are examples. The actual installation paths can be chosen according to the target environment.

The important requirement is to keep the two repositories separate and make both available to Docker through bind mounts.

## 4. Clone the Repositories

Create the installation directory and clone the repositories:

```bash
mkdir pid-land-deployment
cd pid-land-deployment

git clone https://github.com/INGV/pid-land.git
git clone https://github.com/INGV/pid-land-palette.git
```

Create the directories used for logs and persistent data:

```bash
mkdir -p data/log
mkdir -p data/trust
mkdir -p data/version
```

The resulting installation contains two independently maintained Git repositories and a separate area for operational data.

## 5. Configure the Docker Compose Deployment

The Docker Compose file is the main configuration point for the deployment.

Before starting the services, open:

```text
pid-land/build/docker-compose-land.yaml
```

Adapt the host paths in the `volumes` sections to match the actual installation directories.

For example, the application service requires the following mounts:

```yaml
volumes:
  # Application volumes:
  # CORE code
  - /my/path/to/git/pid-land:/usr/src/code

  # DOMAIN code
  - /my/path/to/git/pid-land-palette:/usr/src/code/palette

  # Application logs
  - /my/path/to/data/log/pid-land:/usr/src/code/log

  # Persistent data
  - /my/path/to/data/trust:/var/lib/archive/trust
  - /my/path/to/data/version:/var/lib/archive/version
```

The Nginx service also requires the correct path to its configuration file:

```yaml
volumes:
  - /my/path/to/git/pid-land/build/nginx.conf:/etc/nginx/nginx.conf:ro
```

Replace the example paths with the actual absolute paths on the host system.

The container directory structure is fixed and should not be changed:

| Host directory | Container directory | Purpose |
|---|---|---|
| PID-LAND repository | `/usr/src/code` | Core application and PRISM |
| Palette repository | `/usr/src/code/palette` | Domain-specific implementation |
| Log directory | `/usr/src/code/log` | Application logs |
| Trust archive | `/var/lib/archive/trust` | Persistent archive |
| Version archive | `/var/lib/archive/version` | Version archive |
| Nginx configuration | `/etc/nginx/nginx.conf` | Web proxy configuration |

### Palette Configuration

The Palette repository includes the PID-LAND configuration file:

```text
pid-land-palette/config/pidland-config.yaml
```

This file is made available inside the container through the Palette bind mount.

Review the configuration and adapt its values to the target environment before starting the application.

## 6. Build the Docker Image

PID-LAND uses a Docker image based on Ubuntu 24.04 LTS, providing Python 3 and the system dependencies required by the application.

The image provides the execution environment, while the application code is supplied through the repository bind mounts.

Build the image from the `build` directory:

```bash
cd pid-land/build

docker build -t base-landing:1.4 -f Dockerfile .
```

The build process installs the Python dependencies listed in `requirements.txt` and prepares the container environment.

The resulting image is named:

```text
base-landing:1.4
```

## 7. Start the Docker Services

From the same `build` directory, start the services:

```bash
docker compose -f docker-compose-land.yaml up -d
```

The deployment includes two containers:

| Container | Role |
|---|---|
| `pid-land` | PID-LAND application environment |
| `pid-land_web_proxy` | Nginx reverse proxy |

The Compose configuration exposes the following ports:

- `8888`: PID-LAND application.
- `80`: HTTP access through Nginx.
- `443`: HTTPS access through Nginx.

The Nginx configuration determines how incoming requests are forwarded to the PID-LAND application.

## 8. Start the PID-LAND Application

The current deployment starts the Docker containers independently of the application process.

To start PID-LAND, enter the application container:

```bash
docker exec -it pid-land bash
```

Then execute:

```bash
cd /usr/src/code
python3 pid_land.py
```

The PID-LAND application will start inside the container.

This is the current manual startup procedure. Automatic application startup can be configured through Docker Compose in a subsequent deployment configuration.

## 9. Verify the Deployment

Check the status of the containers:

```bash
docker compose -f docker-compose-land.yaml ps
```

Inspect the application container logs:

```bash
docker logs pid-land
```

Inspect the Nginx container logs:

```bash
docker logs pid-land_web_proxy
```

Additional application logs are written to the host directory mounted at `/usr/src/code/log`.

Once the application is running, verify that the PID-LAND service is reachable through the configured endpoint.

## 10. Updating the Installation

Since PID-LAND and the Palette are maintained in separate repositories, they can be updated independently.

To update PID-LAND:

```bash
cd pid-land
git pull
```

To update the Palette:

```bash
cd pid-land-palette
git pull
```

The application code is mounted into the running container. Therefore, repository updates do not require rebuilding the Docker image, provided that the Python dependencies and the execution environment have not changed.

If the Python dependencies or the Docker execution environment change, rebuild the image:

```bash
cd pid-land/build
docker build -t base-landing:1.4 -f Dockerfile .
```

Restart the services when necessary:

```bash
docker compose -f docker-compose-land.yaml up -d
```

## 11. Deployment Model

The deployment separates three main concerns:

- **Execution environment** — provided by the Docker image.
- **Representation Engine** — provided by the PID-LAND repository and PRISM.
- **Domain-specific representations** — provided by the Palette repository.

Persistent data and operational logs are maintained outside the application container through dedicated host directories.

This organization supports independent development, deployment and maintenance of the core engine and domain-specific implementation.