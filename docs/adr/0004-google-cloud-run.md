# Google Cloud Run for hosting

PedalSafe is served by one Google Cloud Run service built from the repo's `Dockerfile` (see [docs/deploy.md](../deploy.md)). The Street Network is built into the image when it's built, so a new instance only loads it, in about a second. Cloud Run scales to zero, so an idle service is free (ADR 0005 later keeps one instance warm instead), and normal traffic stays within the free monthly allowance (2 million requests, 180,000 vCPU-seconds, 360,000 GiB-seconds). The Google Places key reaches the service from Secret Manager and is restricted to Places API (New), with a daily quota.

One gunicorn worker holds the whole NYC Street Network in memory, about 470 MiB resident, so the service gets 1 GiB.

## Considered Options

- **Render free web service**: needs no card, but its 512 MiB limit is too tight for a 470 MiB worker. It also sleeps after 15 minutes idle and takes about a minute to wake.
- **Koyeb free instance**: also 512 MiB, and its free plan for new users was unclear in December 2026.
- **Hugging Face Spaces**: Docker Spaces now need a paid plan.

## Consequences

- The project needs a billing account with a card. A $5 monthly budget alert and `--max-instances=2` limit what a traffic spike can cost.
- The first request after an idle spell waits for a cold start: pulling the image and loading the Street Network, a few seconds. ADR 0005 removes this by keeping one instance warm.
- Fresh Street Data (#21) reaches the site by building a new image. A weekly rebuild can redeploy the service.
