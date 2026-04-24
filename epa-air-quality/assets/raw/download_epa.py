"""@bruin
name: raw.download_epa
type: python

@bruin"""

import io
import json
import os
import time
import zipfile

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def make_session():
    session = requests.Session()
    retry = Retry(total=5, backoff_factor=2, status_forcelist=[500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    return session


YEARS = [2019, 2020, 2021, 2022, 2023]
OUTPUT_DIR = "epa-air-quality/data"
BASE_URL = "https://aqs.epa.gov/aqsweb/airdata/annual_conc_by_monitor_{year}.zip"

TARGET_POLLUTANTS = {"PM2.5 - Local Conditions", "Ozone", "Carbon monoxide", "Nitrogen dioxide (NO2)", "Sulfur dioxide"}

COLUMNS_KEEP = [
    "State Name",
    "County Name",
    "Site Num",
    "Parameter Name",
    "Arithmetic Mean",
    "Units of Measure",
    "Year",
    "Latitude",
    "Longitude",
    "Datum",
    "Parameter Code",
    "POC",
    "State Code",
    "County Code",
]

os.makedirs(OUTPUT_DIR, exist_ok=True)

session = make_session()
frames = []

for year in YEARS:
    url = BASE_URL.format(year=year)
    dest_csv = os.path.join(OUTPUT_DIR, f"annual_conc_by_monitor_{year}.csv")

    if os.path.exists(dest_csv):
        print(f"[{year}] Already downloaded, skipping.")
        df = pd.read_csv(dest_csv, low_memory=False)
    else:
        print(f"[{year}] Downloading {url} ...")
        for attempt in range(1, 4):
            try:
                resp = session.get(url, timeout=180)
                resp.raise_for_status()
                break
            except Exception as e:
                print(f"[{year}] Attempt {attempt} failed: {e}")
                if attempt == 3:
                    raise
                time.sleep(10 * attempt)

        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            csv_name = next(n for n in zf.namelist() if n.endswith(".csv"))
            with zf.open(csv_name) as f:
                df = pd.read_csv(f, low_memory=False)

        df.to_csv(dest_csv, index=False)
        print(f"[{year}] Saved {len(df):,} rows to {dest_csv}")

    df = df[df["Parameter Name"].isin(TARGET_POLLUTANTS)]
    existing_cols = [c for c in COLUMNS_KEEP if c in df.columns]
    df = df[existing_cols]
    frames.append(df)

combined = pd.concat(frames, ignore_index=True)
print(f"Combined dataset: {len(combined):,} rows")

# Write to BigQuery
import yaml
from google.cloud import bigquery
from google.oauth2 import service_account

bruin_yml = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".bruin.yml")
with open(bruin_yml) as f:
    config = yaml.safe_load(f)

bq_conns = config.get("environments", {}).get("default", {}).get("connections", {}).get("google_cloud_platform", [])
if not bq_conns:
    raise KeyError("BigQuery connection not found in .bruin.yml")

bq_config = bq_conns[0]
project_id = bq_config["project_id"]


def build_bigquery_client(connection_config, default_project_id, repo_root):
    if connection_config.get("use_application_default_credentials"):
        return bigquery.Client(project=default_project_id)

    service_account_json = connection_config.get("service_account_json")
    if service_account_json:
        credentials = service_account.Credentials.from_service_account_info(json.loads(service_account_json))
        return bigquery.Client(project=default_project_id, credentials=credentials)

    creds_file = connection_config.get("service_account_file")
    if not creds_file:
        raise KeyError("BigQuery connection must define ADC, service_account_json, or service_account_file")

    candidate_paths = [creds_file]
    if not os.path.isabs(creds_file):
        candidate_paths.append(os.path.abspath(os.path.join(repo_root, creds_file)))

    creds_basename = os.path.basename(creds_file)
    candidate_paths.append(os.path.join(repo_root, "credentials", creds_basename))

    for candidate in candidate_paths:
        if candidate and os.path.exists(candidate):
            credentials = service_account.Credentials.from_service_account_file(candidate)
            return bigquery.Client(project=default_project_id, credentials=credentials)

    raise FileNotFoundError(
        "BigQuery service account file was not found. "
        "Set a valid relative/absolute path in .bruin.yml or enable use_application_default_credentials."
    )


client = build_bigquery_client(bq_config, project_id, os.path.dirname(bruin_yml))

client.create_dataset(f"{project_id}.raw", exists_ok=True)

table_id = f"{project_id}.raw.epa_combined"
job_config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
job = client.load_table_from_dataframe(combined, table_id, job_config=job_config)
job.result()
print(f"Written {len(combined):,} rows to BigQuery {table_id}")
