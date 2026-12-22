# Deploying to Google Cloud Run

PedalSafe runs at **https://pedalsafe-933068277471.us-east4.run.app**: one Cloud Run service (`pedalsafe`, project `pedalsafe-route-planner`) built from the [`Dockerfile`](../Dockerfile). The Street Network is built into the image, so an instance only loads it at startup (about 1 s). One instance is always warm, so no visitor waits for a cold start; that costs roughly $10–15 a month. See [ADR 0004](adr/0004-google-cloud-run.md) and [ADR 0005](adr/0005-one-warm-instance.md).

| Setting | Value | Why |
| --- | --- | --- |
| Region | `us-east4` (N. Virginia) | Close to NYC; Tier 1 pricing |
| Memory / CPU | 1 GiB / 1 vCPU, startup CPU boost | One worker measures ~470 MiB RSS, too close to 512 MiB |
| Instances | min 1, max 2 | No cold starts (ADR 0005); caps the cost of a traffic spike |
| Concurrency | 40 | One gunicorn worker with 8 threads; routing takes ~10 ms |
| Access | Public (`--allow-unauthenticated`) | It's a public website |
| Google key | Secret Manager → `PEDALSAFE_GOOGLE_API_KEY` | Address Suggestions (ADR 0003); never in the image or the repo |

## One-time setup

```sh
PROJECT=pedalsafe-route-planner   # or a new, globally unique id
REGION=us-east4
BILLING=<billing account id> # gcloud billing accounts list

gcloud projects create $PROJECT --name=PedalSafe   # skip for an existing project
gcloud billing projects link $PROJECT --billing-account=$BILLING
gcloud config set project $PROJECT
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com places.googleapis.com apikeys.googleapis.com billingbudgets.googleapis.com

# The service runs as its own account, which can read only the key's secret.
gcloud iam service-accounts create pedalsafe-run --display-name="PedalSafe on Cloud Run"

# A Places-only key in this project, piped straight into Secret Manager (never printed).
gcloud services api-keys create --display-name=pedalsafe-places \
  --api-target=service=places.googleapis.com --format='value(response.keyString)' \
  | tr -d '\n' | gcloud secrets create pedalsafe-google-api-key --data-file=-
gcloud secrets add-iam-policy-binding pedalsafe-google-api-key \
  --member=serviceAccount:pedalsafe-run@$PROJECT.iam.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor

# An email alert at 50% and 100% of $20 a month.
gcloud billing budgets create --billing-account=$BILLING --display-name=PedalSafe \
  --budget-amount=20USD --threshold-rule=percent=0.5 --threshold-rule=percent=1.0 \
  --filter-projects=projects/$PROJECT
```

Then, in the Cloud Console under **APIs & Services → Places API (New) → Quotas**, lower **Autocomplete requests per day** and **Place Details requests per day** to a cap you're comfortable paying for, such as 300 each. `/suggestions` is public, and this quota is the only thing limiting it (ADR 0003).

## Deploy

```sh
gcloud run deploy pedalsafe --source . --region=$REGION \
  --memory=1Gi --cpu=1 --cpu-boost --min-instances=1 --max-instances=2 --concurrency=40 \
  --service-account=pedalsafe-run@$PROJECT.iam.gserviceaccount.com \
  --set-secrets=PEDALSAFE_GOOGLE_API_KEY=pedalsafe-google-api-key:latest \
  --allow-unauthenticated
```

Cloud Build builds the image from the files `.gcloudignore` lets through: the code, the Dockerfile and `road_data/nyc_road_data.geojson` (`gcloud meta list-files-for-upload` lists them). It takes about 4 minutes, and Cloud Run serves it at the URL it prints. Redeploy the same way after a change. To keep image storage within the free 0.5 GB, keep only the latest two images:

```sh
cat > keep-two.json <<'EOF'
[{"name": "keep-latest-2", "action": {"type": "Keep"}, "mostRecentVersions": {"keepCount": 2}},
 {"name": "delete-rest", "action": {"type": "Delete"}, "condition": {"tagState": "any"}}]
EOF
gcloud artifacts repositories set-cleanup-policies cloud-run-source-deploy \
  --location=$REGION --policy=keep-two.json --no-dry-run
```

To keep one instance warm on a service that's already deployed, without rebuilding, and to raise an existing $5 budget:

```sh
gcloud run services update pedalsafe --region=$REGION --min-instances=1
gcloud billing budgets list --billing-account=$BILLING --format='value(name,displayName)'
gcloud billing budgets update <budget name> --billing-account=$BILLING --budget-amount=20USD
```

## Check it

```sh
URL=$(gcloud run services describe pedalsafe --region=$REGION --format='value(status.url)')
curl -s -o /dev/null -w '%{http_code}\n' "$URL/"
curl -s -o /dev/null -w '%{http_code}\n' "$URL/?origin=Washington+Square+Park&destination=Union+Square"
gcloud run services logs read pedalsafe --region=$REGION --limit=20
```
