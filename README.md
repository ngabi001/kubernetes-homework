# Kubernetes homework

## 1. Application overview

- **Nginx frontend**: serves the HTML page and forwards `/api/*` and `/health` to the backend.
- **Python backend**: Flask API (`/api/message`, `/api/info`, `/api/compute`, `/health`), scaled between 2 and 5 replicas by an HPA.
- **Load generator**: the same Docker image started with `APP_MODE=load-generator`; it calls `/api/compute` through the backend Service.

Everything runs in the namespace `aqvi9s`.

## 2. Architecture

```
Browser
   |  http://<NODE-IP>:30867
   v
Service nginx-frontend (NodePort 30867 -> 80)
   v
Nginx (1 replica)  <--- ConfigMap nginx-config
   |  http://python-backend:23867
   v
Service python-backend (ClusterIP 23867 -> 5000)
   v                                   ^
Python backend (2-5 replicas)          |  http://python-backend:23867
   ^                                   |
HPA python-hpa (CPU target 50%)     Load generator (1 replica) <--- ConfigMap load-generator-config
```

## 3. Docker image creation

```bash
docker build --platform linux/amd64 -t ngabi001/python-homework:1.0 python-app
docker push ngabi001/python-homework:1.0
```

## 4. Kubernetes deployment

```bash
kubectl create namespace aqvi9s
kubectl apply -f k8s/load-generator-configmap.yaml -f k8s/nginx-configmap.yaml
kubectl apply -f k8s/python-service.yaml -f k8s/nginx-service.yaml
kubectl apply -f k8s/
```

The Services come first because Nginx resolves the name `python-backend` when it starts.

## 5. Load generation

| Parameter | Meaning | Initial value |
|---|---|---|
| `BACKEND_URL` | backend Service URL | `http://python-backend:23867` |
| `REQUEST_INTERVAL` | pause between batches (s) | 1 |
| `COMPUTE_DURATION` | length of one calculation (s) | 5 |
| `CONCURRENT_REQUESTS` | parallel requests per batch | 3 |

Profiles used in the experiments (`k8s/load-profiles/`):

| Profile | Interval | Duration | Concurrent |
|---|---|---|---|
| low | 30 | 1 | 1 |
| medium | 10 | 4 | 1 |
| high | 1 | 10 | 10 |

Environment variables are read only when a container starts, so the Deployment has to be restarted after a ConfigMap change. In the Helm chart a checksum annotation on the Pod template does this automatically.

## 6. Resource management

| Component | CPU request | CPU limit | Memory request | Memory limit |
|---|---|---|---|---|
| Python backend | 100m | 500m | 128Mi | 256Mi |
| Nginx | 50m | 250m | 64Mi | 128Mi |
| Load generator | 50m | 200m | 64Mi | 128Mi |

1. **CPU request vs. limit.** The request is what the scheduler reserves for the container when it chooses a node, and it sets the container's share when CPU is scarce. The limit is the maximum the container may use, even if the node is idle.
2. **Above the CPU limit.** The container is throttled: it runs slower, but it is not killed.
3. **Above the memory limit.** The kernel's OOM killer terminates a process in the container. If that is the main process, the container stops with reason `OOMKilled` and is restarted according to the Pod's restart policy.
4. **Why CPU requests matter for HPA.** Utilization is measured as a percentage of the request. Without a CPU request the HPA cannot calculate it and does not scale on this metric.
5. **Largest CPU consumer under high load.** The Python backend, because it performs the calculation. The load generator mostly waits for responses.

## 7. HPA

`python-hpa` keeps the average CPU utilization of the backend Pods near 50% of the 100m request, that is, near 50m per Pod:

```
utilization     = average CPU usage / CPU request
desiredReplicas = ceil(currentReplicas * currentUtilization / targetUtilization)
```

The result is kept between 2 and 5. A Pod may use up to 500m (500% of its request), so even one continuous calculation triggers scaling. Scaling down is delayed by the default 5-minute stabilization window.

## 8. Fault tolerance

- **Deployment**: describes the desired state (image, replica count) and manages rolling updates by creating ReplicaSets.
- **ReplicaSet**: keeps the required number of identical Pods running and creates a replacement when one disappears.
- **Service**: gives a stable name and IP address and forwards traffic to the ready Pods selected by label.
- **Why deleting a Pod does not break the application**: the ReplicaSet creates a new Pod, and meanwhile the Service sends traffic to the remaining ready Pods. Nginx has one replica, so the frontend is unavailable for a few seconds until its replacement is ready.
- **HPA replica count after deleting a Python Pod**: the deletion itself does not change the desired count; the ReplicaSet restores it. The HPA changes the count only if the measured CPU utilization calls for it.

## 9. Helm

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace aqvi9s
./deploy.sh                              # install or upgrade
helm uninstall webapp -n aqvi9s
```

Settings are in `helm/webapp/values.yaml`. The page and the Nginx configuration are edited in `nginx/`; `deploy.sh` copies them into the chart.

`helm uninstall` removes every resource of the release: the Deployments (with their ReplicaSets and Pods), Services, ConfigMaps and the HPA. The namespace remains, because `--create-namespace` creates it outside the release. Running `./deploy.sh` installs the application again.

## 10. Test results

| Test | Evidence |
|---|---|
| Frontend page | ![frontend](results/frontend.png) |
| Backend endpoints | [01-endpoints.txt](results/01-endpoints.txt) |
| Different backend hostnames | [02-hostnames.txt](results/02-hostnames.txt) |
| Low load, two replicas | [03-low.txt](results/03-low.txt) |
| Medium load | [04-medium.txt](results/04-medium.txt) |
| High load, CPU consumption | [05-high.txt](results/05-high.txt) |
| HPA scaling up and down | [06-hpa-watch.txt](results/06-hpa-watch.txt) |
| HPA events | [07-hpa-describe.txt](results/07-hpa-describe.txt) |
| Python Pod recovery | [08-python-recovery.txt](results/08-python-recovery.txt) |
| Nginx Pod recovery | [09-nginx-recovery.txt](results/09-nginx-recovery.txt) |
| HTML update | [10-html-update.txt](results/10-html-update.txt) |
| Rolling update | [11-rolling-update.txt](results/11-rolling-update.txt) |
| Helm lint and template | [12-helm-lint.txt](results/12-helm-lint.txt), [13-helm-template.yaml](results/13-helm-template.yaml) |
| Helm install | [14-helm-install.txt](results/14-helm-install.txt) |
| Helm upgrade | [15-helm-upgrade.txt](results/15-helm-upgrade.txt) |
| Helm uninstall and reinstall | [16-helm-uninstall.txt](results/16-helm-uninstall.txt) |

### Observations

- **HPA:** the medium load already scaled the backend from 2 to 3, 4 and then 5 replicas, because each request loads a single Pod in bursts. Under high load the average utilization was 462% and the replica count stayed at the maximum of 5. After returning to the low load it went back to 2.
- **Python Pod recovery:** a replacement Pod was running within 10 seconds, and all five requests sent meanwhile were answered.
- **Nginx Pod recovery:** the replacement was ready within 6 seconds.
- **Updates:** for the rolling update and the Helm upgrade, `VERSION` and `MESSAGE` in `app.py` were changed and the image was built as `2.0`. The repository contains the initial 1.0 values.
