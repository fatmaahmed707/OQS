# Measurement guide (no results are pre-filled)

Use the **same commit/image, sample data, observation window (e.g. 5 min idle after start) and workload** in each stage.
Record each metric 3 times and use the median. Note hardware (e.g. M1, 8 GB) and VM size (vCPU/RAM).

## Fair workload
```bash
URL=http://<host>:<port>
for i in $(seq 50); do curl -s -c /tmp/cj -H 'Content-Type: application/json' -d '{"username":"student1","password":"..."}' $URL/api/login >/dev/null; curl -s -b /tmp/cj $URL/api/quizzes >/dev/null; done
```
Heavier: `hey -n 2000 -c 20 $URL/api/health` (if installed).

## Commands per metric
| Metric | VM | Docker | Kubernetes | Hybrid |
|---|---|---|---|---|
| Startup time (until `/api/ready` = 200) | `time (sudo systemctl restart quiz-app; until curl -sf localhost:8000/api/ready >/dev/null; do sleep 0.2; done)` | `docker compose down; time (docker compose up -d; until curl -sf localhost:8080/api/ready >/dev/null; do sleep 0.2; done)` | `kubectl delete pod -l app=quiz-app; time kubectl wait --for=condition=ready pod -l app=quiz-app --timeout=180s` | as Kubernetes |
| Disk used | `du -sh /opt/online-quiz-system /var/lib/postgresql; df -h /` | `docker images quiz-app postgres; docker system df -v` | `minikube ssh -- docker images`; `minikube ssh -- df -h /var` | image as K8s + `du -sh /var/lib/postgresql` on VM |
| Idle memory | `free -m; ps -o pid,rss,cmd -C gunicorn,postgres` | `docker stats --no-stream` | `kubectl top pods` (`minikube addons enable metrics-server`) + `minikube ssh -- free -m` | `kubectl top pods` + `free -m` on VM |
| Processes / containers | `ps -e \| wc -l` | `docker ps -q \| wc -l` | `kubectl get pods -A --no-headers \| wc -l` | pods + VM processes |
| Behaviour when app stopped | `sudo systemctl stop quiz-app; curl -i localhost/api/health` (Nginx 502) | `docker stop quiz-app; curl -i localhost:8080` | `kubectl delete pod <name>` -> auto-replaced, other replica serves | as Kubernetes; DB unaffected |
| Recovery after kill | `sudo pkill -9 -f 'gunicorn'; time until curl -sf localhost:8000/api/health >/dev/null; do sleep 0.2; done` | `docker kill quiz-app; time until curl -sf localhost:8080/api/health >/dev/null; do sleep 0.2; done` | `kubectl delete pod <name>; time kubectl wait --for=condition=ready pod -l app=quiz-app --timeout=120s` | as Kubernetes |
| DB persistence | restart `postgresql` + `quiz-app`, count attempts | `docker compose down && up -d`, count | delete DB pod, count | delete app pods, count on VM |
| Multiple instances | second gunicorn port + Nginx upstream edit (manual) | scale needs removing `container_name`/fixed host port (manual) | `time kubectl scale deployment quiz-app --replicas=4` | as Kubernetes |

Count attempts: `select count(*) from quiz_attempts;` via `sudo -u postgres psql quizdb`, `docker exec quiz-db psql -U quizuser quizdb -c ...` or `kubectl exec deploy/quiz-db -- psql -U quizuser quizdb -c ...`.

## Result template
| Metric | VM | Docker | Kubernetes | Hybrid | Notes |
|---|---|---|---|---|---|
| Startup time (s) | | | | | |
| Disk: app (MB) | | | | | |
| Disk: DB / base images (MB) | | | | | |
| Idle RAM app (MB) | | | | | |
| Idle RAM DB (MB) | | | | | |
| Running processes/containers | | | | | |
| Behaviour when app stopped | | | | | |
| Recovery after kill (s) | | | | | |
| Data persists after restart (Y/N) | | | | | |
| Steps/time to run 4 instances | | | | | |
| Mean API latency, same workload (ms) | | | | | |
