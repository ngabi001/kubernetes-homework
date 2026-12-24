Fault tolerance and application recovery

- Deployment: describes the desired state (image, replica count) and manages rolling updates by creating ReplicaSets.
- ReplicaSet: keeps the required number of identical Pods running and creates a replacement when one disappears.
- Service: gives a stable name and IP address and forwards traffic to the ready Pods selected by label.
- Why deleting a Pod does not break the application: the ReplicaSet creates a new Pod, and meanwhile the Service sends traffic to the remaining ready Pods. Nginx has one replica, so the frontend is unavailable for a few seconds until its replacement is ready.
- HPA replica count after deleting a Python Pod: the deletion itself does not change the desired count; the ReplicaSet restores it. The HPA changes the count only if the measured CPU utilization calls for it.
