# Online Quiz System – Tools and Technologies

## Project Overview

The Online Quiz System is a web-based educational application that allows students to take quizzes, submit answers, and view their results. Administrators can create and manage quizzes, questions, and student results.

This project uses different technologies to develop the application, manage its database, prepare deployment environments, and test its functionality.

---

## 1. Application Development

| Technology | Description | Purpose |
|---|---|---|
| Python | A high-level programming language. | Used to develop the backend logic. |
| Flask | A lightweight Python web framework. | Used to build the backend and API endpoints. |
| HTML | A markup language. | Used to structure website pages. |
| CSS | A styling language. | Used to design and format the user interface. |
| JavaScript | A programming language. | Used to add interactivity and communicate with the backend. |

## 2. Database and Backend Support

| Technology | Description | Purpose |
|---|---|---|
| PostgreSQL | A relational database management system. | Stores users, quizzes, questions, choices, and results. |
| SQLAlchemy | A Python Object-Relational Mapper (ORM). | Connects the application to PostgreSQL and manages database operations. |
| psycopg2 | A PostgreSQL adapter for Python. | Allows Python to communicate with PostgreSQL. |
| Gunicorn | A Python WSGI HTTP server. | Serves the Flask application. |
| Python Virtual Environment (venv) | An isolated Python environment. | Manages project dependencies separately from system packages. |
| Environment Variables | External configuration values. | Manage database credentials and application settings separately from source code. |

## 3. Virtual Machine Environment

| Technology | Description | Purpose |
|---|---|---|
| VMware Fusion | Virtualization software for macOS. | Creates and runs the Ubuntu virtual machine. |
| Ubuntu Linux | A Linux operating system. | Provides the environment for installing and running the application. |
| rsync | A file synchronization and transfer tool. | Transfers project files from the MacBook to the virtual machine. |
| Bash / Linux Terminal | A command-line shell. | Used to install packages, execute commands, and manage the VM. |

## 4. Containerization

| Technology | Description | Purpose |
|---|---|---|
| Docker | A containerization platform. | Packages the application and its dependencies into containers. |
| Dockerfile | A file containing image-building instructions. | Defines how to build the application image. |
| Docker Compose | A tool for managing multiple containers. | Defines and manages the application and database services together. |
| Docker Volumes | Persistent storage for containers. | Keeps database data even when containers are removed. |
| Docker Networks | Virtual networks for containers. | Allow the application and database containers to communicate. |

## 5. Container Orchestration

| Technology | Description | Purpose |
|---|---|---|
| Kubernetes | A container orchestration platform. | Manages containers, replicas, scaling, and application availability. |
| Minikube | A tool for running Kubernetes locally. | Creates a local Kubernetes cluster for development and testing. |
| kubectl | The Kubernetes command-line tool. | Communicates with and manages the Kubernetes cluster. |
| YAML | A human-readable configuration format. | Defines Kubernetes resources such as Deployments, Services, and ConfigMaps. |

## 6. Web Server and Deployment Configuration

| Technology | Description | Purpose |
|---|---|---|
| Nginx | A web server and reverse proxy. | Prepared to handle incoming requests and forward them to Gunicorn. |
| systemd | A Linux service manager. | Used to prepare the application service configuration. |
| Entrypoint Script | A startup shell script. | Waits for the database and starts the application container. |

## 7. Testing Tools

| Technology | Description | Purpose |
|---|---|---|
| pytest | A Python testing framework. | Tests application logic, grading, and input validation. |
| Playwright | A browser automation framework. | Tests website functionality through automated browser interactions. |
| Chromium | An open-source web browser. | Runs the automated Playwright browser tests. |

---

## 8. Project Architecture

The application follows a client-server architecture:

```text
              Student / Admin
                    |
                    v
             Frontend Interface
             HTML / CSS / JavaScript
                    |
                    v
              Flask Backend
                 (Python)
                    |
                    v
               SQLAlchemy
                    |
                    v
              PostgreSQL
                Database
```

## 9. Deployment Approaches

The project explores four deployment approaches:

1. **Virtual Machine Deployment:** Preparing the application to run in an Ubuntu virtual machine.
2. **Docker Deployment:** Preparing containers for the application and database using Docker and Docker Compose.
3. **Kubernetes Deployment:** Preparing Kubernetes resources to manage and orchestrate the application containers using Minikube.
4. **Hybrid Deployment:** Preparing an architecture where the application runs on Kubernetes while the database runs on a separate virtual machine.

## 10. Current Project Progress

| Component | Current Status |
|---|---|
| Frontend Development | Completed |
| Backend Development | Completed |
| PostgreSQL Database Setup | Installed and running on the VM |
| Python Environment and Dependencies | Prepared |
| Python–PostgreSQL Connection | Successfully tested |
| Unit Testing | 21 tests passed |
| Browser Testing | 18 checks passed using a mock API |
| Ubuntu Virtual Machine | Set up |
| Docker Configuration | Prepared |
| Kubernetes Configuration | Prepared |
| Minikube Cluster | Running; node status verified as Ready |
| Nginx Configuration | Prepared |
| Full Application Deployment | Still in progress |
| Hybrid Deployment | Still in progress |

## 11. Summary

The project combines web development, database management, virtualization, containerization, and container orchestration.

The main objective is to deploy the same Online Quiz System using different infrastructure approaches and understand how each approach handles application deployment, scalability, resource management, and data persistence.

**Note:** Prepared configuration files do not necessarily mean that the corresponding deployment has been completed or tested.
