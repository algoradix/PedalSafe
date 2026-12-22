# One warm Cloud Run instance

The `pedalsafe` service now keeps one instance running at all times (`--min-instances=1`). This reverses the scale-to-zero part of ADR 0004. With no warm instance, the first visitor after an idle spell waited a few seconds for a cold start: pulling the image and loading the Street Network. With one instance always warm, nobody waits.

A warm instance is billed all the time, at Cloud Run's lower idle rate when it isn't handling requests. For 1 vCPU and 1 GiB in `us-east4`, that works out to roughly $10–15 a month, after the free allowance. The budget alert goes up from $5 to $20 a month. `--max-instances=2` still limits what a traffic spike can cost.

## Considered Options

- **Scale to zero (ADR 0004)**: free, but the first visitor after an idle spell waits for a cold start.
- **A Cloud Scheduler ping every few minutes**: almost free, but Cloud Run doesn't promise to keep an instance alive between requests, so a visitor can still hit a cold start.
- **A free always-on VM (Compute Engine e2-micro or Oracle Cloud Always Free)**: free and always on, but we would have to run OS updates, restarts, TLS certificates and deploys ourselves. Cloud Run does all of that.
- **A cheap paid host (Fly.io, Hetzner)**: about $5 a month, but it means moving off a setup that already works.

## Consequences

- The project costs roughly $10–15 a month instead of nothing. Check this against the Cloud Run pricing calculator and the billing report after the first month.
- The deploy command sets `--min-instances=1`. A deploy that leaves the flag out keeps the service's current value, but a deploy that sets `--min-instances=0` turns the warm instance off again.
