import pandas as pd
import streamlit as st

from linkedin_agent import LinkedInJobAgent


DEFAULT_KEYWORDS = [
    "Founder's Office",
    "GTM",
    "Growth",
    "Growth Marketing",
    "Business Operations",
]
DEFAULT_LOCATIONS = [
    "Bengaluru, Karnataka, India",
    "United States",
    "Remote",
]

st.set_page_config(page_title="Startup Jobs Agent", layout="wide")
st.title("LinkedIn Startup Jobs Agent")
st.caption(
    "Fetches jobs posted in the last 24 hours, sorted by newest, and enriches with apply/easy-apply and founder LinkedIn links."
)

with st.sidebar:
    st.header("Search settings")
    keywords_raw = st.text_area("Role keywords (one per line)", "\n".join(DEFAULT_KEYWORDS), height=160)
    locations_raw = st.text_area("Locations (one per line)", "\n".join(DEFAULT_LOCATIONS), height=140)
    limit = st.slider("Max jobs", min_value=10, max_value=200, value=60, step=10)

run = st.button("Search / Run", type="primary")

if run:
    keywords = [k.strip() for k in keywords_raw.splitlines() if k.strip()]
    locations = [l.strip() for l in locations_raw.splitlines() if l.strip()]

    if not keywords or not locations:
        st.error("Please add at least one keyword and one location.")
        st.stop()

    with st.spinner("Collecting jobs from LinkedIn guest endpoints..."):
        agent = LinkedInJobAgent()
        jobs = agent.run(keywords=keywords, locations=locations, limit=limit)

    if not jobs:
        st.warning("No jobs found for the provided filters in the last 24 hours.")
        st.stop()

    df = pd.DataFrame([job.__dict__ for job in jobs])
    df = df.rename(
        columns={
            "title": "Role",
            "company": "Company",
            "location": "Location",
            "listed_at": "Posted",
            "listed_minutes_ago": "Minutes Ago",
            "job_url": "Job Link",
            "apply_url": "Apply Link",
            "is_easy_apply": "Easy Apply",
            "founder_name": "Founder",
            "founder_linkedin_url": "Founder LinkedIn",
        }
    )

    st.success(f"Found {len(df)} jobs.")
    st.dataframe(
        df[
            [
                "Role",
                "Company",
                "Location",
                "Posted",
                "Easy Apply",
                "Apply Link",
                "Founder",
                "Founder LinkedIn",
                "Job Link",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("Download CSV", data=csv, file_name="linkedin_startup_jobs.csv", mime="text/csv")
else:
    st.info("Configure filters in the sidebar and click **Search / Run**.")
