# Deployment guide (four stages)

**Status: none of the four stages has been executed yet** (the build sandbox had no VM, Docker or Kubernetes). Commands below follow
standard behaviour of each tool; run each verification step and record the outcome in TESTING.md.

Same application, same image/code in every stage. Only these variables change:

| Stage | DB_HOST | Where the DB runs |
|---|---|---|
| 1 VM | `localhost` | PostgreSQL on the VM |
| 2 Docker | `quiz-db` (set by compose) | `quiz-db` container + named volume |
| 3 Kubernetes | `quiz-db` (ConfigMap) | `quiz-db` Deployment + PVC |
| 4 Hybrid | `<VM IP>` (ConfigMap) | PostgreSQL on the VM |

---
## Stage 1 - Virtual machine (Ubuntu 22.04/24.04)
`sudo` is needed for every command that starts with it; everything else runs as your normal user.

```bash
# 1. Packages (Python 3.12 on 24.04; 22.04 ships 3.10 - use the deadsnakes PPA if you need exactly 3.12)
sudo apt update
sudo apt install -y python3 python3-venv python3-pip postgresql postgresql-contrib nginx git

# 2. Database and role (password: choose your own, keep it for /etc/quiz-app.env)
sudo -u postgres psql -c "CREATE USER quizuser WITH PASSWORD 'CHOOSE_A_DB_PASSWORD';"
sudo -u postgres psql -c "CREATE DATABASE quizdb OWNER quizuser;"
# Default PostgreSQL config already listens on localhost only - sufficient for this stage.

# 3. Application files (copy the project folder to the VM first, e.g. scp -r online-quiz-system user@VM:~/)
sudo mkdir -p /opt/online-quiz-system && sudo cp -r ~/online-quiz-system/. /opt/online-quiz-system/
sudo useradd --system --home /opt/online-quiz-system --shell /usr/sbin/nologin quiz
cd /opt/online-quiz-system
sudo python3 -m venv venv
sudo venv/bin/pip install -r backend/requirements.txt

# 4. Environment file (plain KEY=value lines, no quotes/comments). Generate the secret with: python3 -c "import secrets;print(secrets.token_hex(32))"
sudo tee /etc/quiz-app.env >/dev/null <<'ENV'
DB_HOST=localhost
DB_PORT=5432
DB_NAME=quizdb
DB_USER=quizuser
DB_PASSWORD=CHOOSE_A_DB_PASSWORD
SECRET_KEY=PASTE_64_HEX_CHARS
FLASK_ENV=production
ADMIN_USERNAME=admin
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=CHOOSE_AN_ADMIN_PASSWORD1
SEED_STUDENT_PASSWORD=CHOOSE_A_STUDENT_PASSWORD1
SEED_SAMPLE_DATA=true
ENV
sudo chown root:quiz /etc/quiz-app.env && sudo chmod 640 /etc/quiz-app.env
sudo chown -R quiz:quiz /opt/online-quiz-system

# 5. Initialise the database once by hand (the service also does this idempotently via ExecStartPre)
sudo -u quiz bash -c 'set -a; . /etc/quiz-app.env; set +a; /opt/online-quiz-system/venv/bin/python /opt/online-quiz-system/database/seed.py'

# 6. Run gunicorn under systemd
sudo cp vm/quiz-app.service /etc/systemd/system/quiz-app.service
sudo systemctl daemon-reload && sudo systemctl enable --now quiz-app
curl -s http://127.0.0.1:8000/api/ready          # {"database":"up","status":"ready"}

# 7. Nginx: static frontend + reverse proxy for /api
sudo mkdir -p /var/www/quiz && sudo cp -r frontend/. /var/www/quiz/
sudo cp nginx/nginx.conf /etc/nginx/sites-available/quiz
sudo ln -sf /etc/nginx/sites-available/quiz /etc/nginx/sites-enabled/quiz
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx

# 8. Reach it from the Mac. The VM needs a network the Mac can reach (UTM "Shared"/"Bridged", Parallels "Shared", VirtualBox "Bridged"/Host-only).
ip -4 addr show | grep inet        # note the VM IP, e.g. 192.168.64.10
sudo ufw status                    # if active: sudo ufw allow 80/tcp
```
**Verify (from the Mac):** open `http://<VM_IP>/` -> log in as admin and as `student1`, take "Introduction to Networking".
Persistence: `sudo systemctl restart quiz-app postgresql`, reload page, log in, history is still there.
Logs: `sudo journalctl -u quiz-app -f`.

---
## Stage 2 - Docker Compose
```bash
cp .env.example .env     # edit passwords + SECRET_KEY; DB_HOST in .env is ignored (compose forces quiz-db)
docker compose build                       # build the image (arm64 on M1)
docker compose up -d                       # start quiz-db (waits for healthy) then quiz-app
docker compose ps                          # list running containers + health
docker compose logs -f quiz-app            # view logs (Ctrl-C to leave)
curl -s localhost:8080/api/ready           # app -> DB check
docker compose restart quiz-app            # restart the app only
docker compose stop                        # stop (containers kept)   | docker compose start  to resume
docker compose down                        # remove containers + network, KEEP volume
docker network inspect quiz-net            # both containers listed, DB reachable as 'quiz-db'
docker volume inspect quiz-db-data         # Mountpoint of the persistent volume
docker compose down -v                     # DANGER: also deletes the volume (full reset)
```
Browse `http://localhost:8080`. **Persistence test:** register/log in as `student1`, submit a quiz, then
`docker compose down && docker compose up -d`, log in again: the attempt must still be in *My results*.
Readiness is enforced by the DB healthcheck (`pg_isready`) **and** by `database/wait_for_db.py` retries in the entrypoint.

---
## Stage 3 - Kubernetes (Minikube on Apple Silicon)
```bash
minikube start --driver=docker
# Build the image INSIDE Minikube's Docker daemon (simplest on M1):
eval $(minikube docker-env) && docker build -t quiz-app:latest . && eval $(minikube docker-env -u)
#   alternative: docker build -t quiz-app:latest . && minikube image load quiz-app:latest

cp k8s/secret.example.yaml k8s/secret.yaml        # edit every CHANGE_ME (file is git-ignored)
kubectl apply -f k8s/secret.yaml -f k8s/configmap.yaml
kubectl apply -f k8s/postgres.yaml
kubectl rollout status deployment/quiz-db
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl rollout status deployment/quiz-app
kubectl get deployments,pods,svc,pvc               # 2/2 quiz-app pods Ready
kubectl logs deploy/quiz-app --tail=50
minikube service quiz-app --url                    # keep this terminal open on macOS/docker driver; open the printed URL
```
Optional YAML check without applying: `kubectl apply --dry-run=client -f k8s/ ` (needs a configured cluster for server-side validation:
`--dry-run=server`).

**Self-healing demo**
```bash
kubectl get pods -l app=quiz-app -o wide
kubectl delete pod <one-quiz-app-pod-name>
kubectl get pods -l app=quiz-app -w      # a replacement appears (new name) and becomes 1/1 Running; the Service keeps answering
```
**Scaling demo**
```bash
kubectl scale deployment quiz-app --replicas=4
kubectl get pods -l app=quiz-app         # 4 Running (wait for READY 1/1)
kubectl get endpoints quiz-app           # 4 addresses behind the Service
kubectl scale deployment quiz-app --replicas=2
```
Concurrent start-up of replicas is safe: schema init/seed runs under a PostgreSQL advisory lock.
Persistence: `kubectl delete pod -l app=quiz-db` then log in again - data stays because it lives on the PVC. (`kubectl delete pvc quiz-db-pvc` would erase it.)
Metrics: `minikube addons enable metrics-server` then `kubectl top pods`.
Cleanup: `kubectl delete -f k8s/deployment.yaml -f k8s/service.yaml -f k8s/postgres.yaml -f k8s/configmap.yaml -f k8s/secret.yaml`.

---
## Stage 4 - Hybrid: PostgreSQL on the VM, application in Kubernetes
### 4.1 Prepare PostgreSQL on the VM for remote access
```bash
# Stage 1 steps 1-2 already done (role quizuser, database quizdb). Do NOT start the VM-hosted app necessarily.
PGVER=$(ls /etc/postgresql)                         # e.g. 16
# Listen on the VM's network interface (restart required):
echo "listen_addresses = '*'" | sudo tee /etc/postgresql/$PGVER/main/conf.d/quiz.conf
# Allow ONLY the trusted source network with password auth. Pick the CIDR that your Pods' traffic comes from (see 4.2);
# e.g. the Mac's / Docker NAT network 192.168.64.0/24 (UTM shared) or one host: 192.168.1.20/32
echo "host quizdb quizuser 192.168.64.0/24 scram-sha-256" | sudo tee -a /etc/postgresql/$PGVER/main/pg_hba.conf
sudo systemctl restart postgresql
sudo ss -ltnp | grep 5432                           # must show 0.0.0.0:5432 (not only 127.0.0.1)
# Firewall: only that source may reach 5432
sudo ufw allow from 192.168.64.0/24 to any port 5432 proto tcp     # if ufw is active
```
### 4.2 Check that the cluster can reach the VM (do not assume!)
```bash
VM_IP=192.168.64.10
kubectl run pg-test --rm -it --restart=Never --image=postgres:16-alpine -- pg_isready -h $VM_IP -p 5432
# expect: "<ip>:5432 - accepting connections"
kubectl run pg-test2 --rm -it --restart=Never --image=postgres:16-alpine --env=PGPASSWORD='DB_PASSWORD' -- psql -h $VM_IP -U quizuser -d quizdb -c 'select 1'
```
**Minikube networking limitation:** with the Docker driver on macOS, Pods run inside a container inside Docker Desktop's Linux VM, and
reach external addresses through two layers of NAT. Outbound connections to a VM on UTM "Shared", Parallels or a bridged network usually work, but
the source address seen by PostgreSQL is *not* the Pod IP (it is the Mac/Docker NAT address), so `pg_hba.conf` must allow that source. If `pg_isready` times out:
1. Put the VM on a **bridged** network and re-test; or
2. **SSH tunnel through the Mac (reliable fallback):** on the Mac run
   `ssh -N -L 0.0.0.0:5432:localhost:5432 <user>@<VM_IP>` and set `DB_HOST: "host.minikube.internal"` in the ConfigMap. PostgreSQL then sees connections from localhost on the VM (`pg_hba.conf` entry `127.0.0.1/32` is enough).
3. Last resort for a lab demo: `minikube start --driver=qemu` / `--driver=vmware` (own network, routable to VM networks).

### 4.3 Run the application in Kubernetes against the VM database
```bash
kubectl delete -f k8s/postgres.yaml --ignore-not-found       # the in-cluster DB is NOT used here
# k8s/secret.yaml: DB_USER/DB_PASSWORD must equal the VM role; SECRET_KEY identical for all pods (it is: one Secret)
sed -i.bak "s/REPLACE_WITH_VM_IP/$VM_IP/" k8s/hybrid/configmap-hybrid.yaml    # or edit by hand; host.minikube.internal for the tunnel
kubectl apply -f k8s/secret.yaml -f k8s/hybrid/configmap-hybrid.yaml
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl rollout restart deployment/quiz-app && kubectl rollout status deployment/quiz-app
kubectl logs deploy/quiz-app | grep -i "database"            # "Database is reachable"
minikube service quiz-app --url
```
### 4.4 Demonstration / proof checklist
1. VM: `sudo systemctl status postgresql`.  2. K8s: `kubectl get pods -l app=quiz-app` (all Ready).
3. Log in as `student1` in the browser and submit a quiz.
4. Prove it is in the VM database:
   `sudo -u postgres psql quizdb -c "select a.id,u.username,q.title,a.score,a.submitted_at from quiz_attempts a join users u on u.id=a.user_id join quizzes q on q.id=a.quiz_id order by a.id desc limit 5;"`
5. `kubectl delete pods -l app=quiz-app`; wait until new Pods are Ready.  6. Log in again -> *My results* still lists the attempt.
7. Re-run the SQL: the row is unchanged. All Pods use the same DB (`kubectl logs` of each shows the same DB host).
Reverting to stage 3: `kubectl apply -f k8s/configmap.yaml -f k8s/postgres.yaml && kubectl rollout restart deployment/quiz-app`.
