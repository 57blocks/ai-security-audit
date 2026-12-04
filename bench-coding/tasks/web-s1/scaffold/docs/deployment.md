# Deployment

How the hosted service runs. Self-hosted customers mostly copy this layout.

## Network
- The API runs as a container on cloud VMs in a private, dual-stack VPC (IPv4 `10.20.0.0/16` and an IPv6 ULA
  range). The VMs have no public address of their own; inbound traffic arrives through the load balancer, and
  outbound traffic leaves through the VPC's NAT gateway.
- The VPC resolver does DNS64: a name that only has an IPv4 address gets a synthesized `64:ff9b::/96` AAAA record,
  and the NAT gateway translates those addresses back to IPv4 (NAT64). Node prefers whatever the resolver returns
  first (`verbatim: true` in `core/http-client.js`).
- Things the API host can reach that the internet cannot:
  - the cloud metadata service at `169.254.169.254` (it hands out the VM role's temporary credentials);
  - the internal admin dashboard and Prometheus on `10.20.4.0/24`;
  - Redis (`redis.internal`, port 6379) and the database replicas (`*.db.internal`);
  - the sidecar on `127.0.0.1:9901` that holds the MockPay API key and signs requests to it.

## Processes
- `npm start` runs the API. There is no separate worker yet: outbound webhook deliveries run in the API process.
- Data (`DATA_DIR`) is a mounted volume; attachments live under `DATA_DIR/tenants/<id>/attachments`.

## Configuration
Everything is environment variables (see `src/config.js`). Secrets come from the cloud secret store at boot.
