import streamlit as st
import pandas as pd
import requests
import time
from io import BytesIO

BASE_URL = "https://app.salsify.com/api/orgs"

FIELDS = [
    "Status",
    "Attributes Core",
    "Created  Data",
    "Publication date",
    "Variations Group ID",
    "Validation: Content Salsify Creation Computed",
]

st.set_page_config(page_title="Salsify SKU Checker", layout="wide")

st.title("Salsify SKU Attribute Checker")

# Inputs
org_id = st.text_input(
    "Org ID",
    value="s-852ea8aa-b3aa-44b6-8c04-7bc2acefd665"
)

api_token = st.text_input("API Token", type="password")

single_sku = st.text_input("Single SKU")
csv_file = st.file_uploader("Upload CSV (column must be 'SKU')", type=["csv"])


def get_skus():
    if csv_file:
        df = pd.read_csv(csv_file)
        if "SKU" not in df.columns:
            st.error("CSV must contain a column named 'SKU'")
            return []
        return df["SKU"].dropna().astype(str).tolist()
    elif single_sku:
        return [single_sku.strip()]
    return []


def start_export(skus):
    url = f"{BASE_URL}/{org_id}/export_runs"

    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json"
    }

    payload = {
        "properties": FIELDS,
        "filter": {
            "product": {
                "sku": {"$in": skus}
            }
        }
    }

    response = requests.post(url, json=payload, headers=headers)
    response.raise_for_status()
    return response.json()["id"]


def wait_for_export(export_id):
    url = f"{BASE_URL}/{org_id}/export_runs/{export_id}"
    headers = {"Authorization": f"Bearer {api_token}"}

    while True:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()

        if data["status"] == "completed":
            return data["data"]["url"]

        if data["status"] == "failed":
            raise Exception("Export failed")

        time.sleep(2)


def download_results(download_url):
    response = requests.get(download_url)
    response.raise_for_status()
    return pd.read_csv(BytesIO(response.content))


if st.button("Fetch Data"):
    skus = get_skus()

    if not api_token:
        st.error("API token is required")
        st.stop()

    if not skus:
        st.error("Provide at least one SKU or upload a CSV")
        st.stop()

    try:
        with st.spinner("Starting export..."):
            export_id = start_export(skus)

        with st.spinner("Waiting for Salsify to process..."):
            download_url = wait_for_export(export_id)

        df = download_results(download_url)

        # Keep only relevant columns if available
        columns = ["sku"] + [c for c in FIELDS if c in df.columns]
        df = df[columns]

        st.success("Data retrieved successfully")
        st.dataframe(df, use_container_width=True)

        st.download_button(
            label="Download CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="salsify_results.csv",
            mime="text/csv"
        )

    except Exception as e:
        st.error(f"Error: {e}")
