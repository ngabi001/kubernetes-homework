# Helm chart

Deploys the Nginx frontend, the Python backend with its HPA, and the load generator.
All settings are in `values.yaml`. Install or upgrade with `./deploy.sh` from the repository root.

`files/` holds copies of `nginx/nginx.conf` and `nginx/index.html`, refreshed by `deploy.sh`. Edit the originals.
The backend port in the Nginx configuration is always set from `python.service.port`.

`python.replicas` applies to the first installation. Afterwards the HPA controls the replica count and upgrades keep it.
