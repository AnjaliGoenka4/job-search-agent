# LinkedIn Startup Jobs Agent

A small Streamlit app that runs a LinkedIn jobs agent when you click **Search / Run**.

## What it does

- Fetches LinkedIn jobs posted in the **last 24 hours**.
- Sorts by **newest first**.
- Focuses on startup-style roles like **Founder's Office**, **GTM**, and **Growth**.
- Supports location filters for **Bengaluru (BLR)** and **US/Remote**.
- Extracts the **Apply / Easy Apply** link (when available from LinkedIn job guest page).
- Enriches each company with a best-effort **founder LinkedIn profile URL**.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Notes

- LinkedIn can throttle, change HTML, or require auth for some jobs; if so some apply links may be blank.
- Founder enrichment is best-effort via public web search and may return the closest founder/CEO match.
- This implementation uses LinkedIn public guest endpoints and does not automate login.
