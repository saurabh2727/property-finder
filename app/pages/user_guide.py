import streamlit as st


def render_user_guide_page():
    """Render the user guide for Property Insight."""

    st.title("User Guide")
    st.caption("Everything you need to know about how this platform works — from data import to suburb recommendations.")

    st.markdown("---")

    # ── Platform overview ─────────────────────────────────────────────────────
    with st.expander("Platform Overview", expanded=True):
        col1, col2 = st.columns([3, 2])
        with col1:
            st.markdown("""
**Property Insight** is a suburb recommendation engine for Australian buyer's agents.

The platform combines multiple real-world data sources with a Hybrid Recommender to score and rank suburbs
against a specific client's goals. The output is a ranked list with dimension-level transparency and
a presentation-ready PDF report.

**Core idea**: instead of manually comparing spreadsheets, you upload a client discovery document,
fetch enriched suburb data, and get a ranked list that explains *why* each suburb suits (or doesn't suit) your client.
            """)
        with col2:
            st.info("""
**5-step workflow:**
1. Customer Profile
2. Data Import
3. Recommendations
4. Agent Review
5. Reports
            """)

    # ── Step 1 ────────────────────────────────────────────────────────────────
    with st.expander("Step 1 — Customer Profile"):
        col1, col2 = st.columns([3, 2])
        with col1:
            st.markdown("""
**What happens here:**
Upload a client discovery questionnaire (PDF, Word, or plain text) and GPT-4o extracts a structured profile.
Alternatively, fill in the manual form or load a sample profile.

**What gets extracted:**
- **Financial profile**: annual income, available equity, loan capacity, cash available
- **Investment goals**: primary purpose (capital growth / rental income / both), timeline, target yield, risk tolerance
- **Property preferences**: preferred suburbs, property types, bedroom range, budget min/max
- **Lifestyle factors**: importance of CBD proximity, school quality, transport access, shopping amenities
- **Experience level & buying readiness**

**After generation:**
- Click **Edit Profile** to correct any extraction errors
- The profile drives dimension weights and hard budget filters in the recommender
            """)
        with col2:
            st.success("""
**Tips:**
- The richer the discovery doc, the better the match
- Explicitly state suburb names — the AI extracts them verbatim
- "High" school_quality → system infers Family mode weights
- "High" transport_access → Young Professional mode
- Risk tolerance "low" + growth purpose → Investor - Yield (conservative)
            """)

    # ── Step 2 ────────────────────────────────────────────────────────────────
    with st.expander("Step 2 — Data Import"):
        st.markdown("""
**Two paths:**

**A) Upload a CSV/Excel file** — supports HtAG format with standard column names
(Suburb, State, Median Price, Rental Yield on Houses, 10 yr Avg. Annual Growth, Distance (km) to CBD, etc.)

**B) Fetch from live data sources** — select sources in the Data Import page and click Fetch:
        """)

        sources_data = {
            "Source": [
                "Domain API", "ABS Census (SA2)", "ABS SEIFA",
                "ABS ERP (Population)", "ABS Building Approvals",
                "NSW / VIC / QLD Sales Data", "ACARA Schools",
                "OpenStreetMap Amenities", "Walkscore API",
                "Transport (GTFS)", "Crime Data",
                "Flood Risk", "Bushfire Risk",
                "ABS Labour Force",
            ],
            "Key columns provided": [
                "domain_median_list_price, domain_median_rental_estimate",
                "median_personal_income_weekly, owner_occupied_pct, household_size",
                "seifa_irsd_decile, seifa_irsad_decile, seifa_irsad_score",
                "pop_growth_rate_5yr, estimated_resident_population",
                "total_approvals_12m",
                "nsw/vic_median_sale_price, median_rent_weekly_actual",
                "school_quality_score, school_icsea_median, naplan_mean_score",
                "cafe_count, park_count, restaurant_count, supermarket_count",
                "walkability_score, bike_score",
                "transit_score, train_station_count, bus_stop_count, tram_stop_count",
                "crime_risk_score, crime_incidents_per_1000",
                "flood_risk_score",
                "bushfire_risk_score",
                "employment_score, labour_force_participation_rate, unemployment_rate",
            ],
        }
        import pandas as pd
        st.dataframe(pd.DataFrame(sources_data), use_container_width=True, hide_index=True)

        st.markdown("""
**After fetching**, click **Merge All Sources** to combine everything into one suburb-level DataFrame.
The merger uses suburb name + state as the join key. Columns from multiple sources are added side-by-side.

**Data quality note**: Not all suburbs will have all columns — the recommender handles missing data gracefully
by using proxy signals (SEIFA) or defaulting to a neutral 0.5 score.
        """)

    # ── Step 3 ────────────────────────────────────────────────────────────────
    with st.expander("Step 3 — Recommendations (Hybrid Recommender)"):
        st.markdown("### How the Hybrid Recommender works")

        tab1, tab2, tab3, tab4 = st.tabs([
            "7 Dimensions", "Recommendation Modes", "Scoring Formula", "What you control"
        ])

        with tab1:
            st.markdown("""
The **Suburb Intelligence Layer** scores every suburb on 7 normalized dimensions (0 = worst, 1 = best):

| Dimension | What it measures | Key data |
|-----------|-----------------|----------|
| **Affordability** | How well suburb fits the budget | Median Price, rent (lower = higher score). Proxy: SEIFA IRSD when price missing |
| **Schools** | Education quality | school_quality_score, ICSEA median, NAPLAN scores, school count |
| **Safety** | Low crime | crime_risk_score, incidents per 1000 (inverted) |
| **Transport** | Connectivity | transit_score, train/bus/tram stops, CBD distance (inverted) |
| **Lifestyle** | Amenity richness | walkability, cafe/park/restaurant/supermarket counts, amenity_score |
| **Employment** | Job market health | employment_score, labour force participation, unemployment rate (inverted) |
| **Investment** | Growth / yield potential | 10yr growth, rental yield, pop growth, SEIFA IRSAD. Negative: vacancy rate, flood/bushfire risk |

**Data quality colours** in the dimension bar chart:
- 🟢 Green (≥0.65): strong real-data score
- 🟡 Yellow (0.40–0.65): moderate
- 🔴 Red (<0.40): weak / below average
- 🟠 Orange (hatched): score derived from proxy data (SEIFA) — less reliable
- ⬜ Grey: no data at all — score defaulted to neutral 0.5
            """)

        with tab2:
            st.markdown("""
The system **auto-infers** a mode from the client profile, or you can override it manually:

| Mode | When inferred | Investment weight |
|------|--------------|------------------|
| **Home Buyer** | Default | 0% |
| **Family** | school_quality = "high" | 0% |
| **Young Professional** | transport_access = "high" | 0% |
| **Investor – Growth** | growth purpose + medium/high risk | 50% |
| **Investor – Yield** | rental/income purpose, OR growth + low risk | 40% |

**Custom weights**: use the 7 sliders on the Recommendations page to override mode defaults.

**Natural language intent**: type something like *"I want safe suburbs near CBD with good schools"*
and the system calls GPT to convert your words into 7 dimension weights automatically.
            """)

        with tab3:
            st.markdown("""
After scoring dimensions, three signals are combined:

**1. Suburb Score** (0–1) — weighted average of all 7 dimension scores using the active mode weights.

**2. Content Similarity** (0–1) — cosine similarity between the suburb's dimension vector and the
user's weight vector. High when the suburb's profile closely matches what the client cares about.

**3. Preference Alignment** (0–1) — how well the suburb fits the specific client constraints:
  - Is the Median Price within the stated budget? (score 1.0 if yes, tapers off outside)
  - Is the suburb in the client's preferred suburb list? (+0.2 bonus)

**Final score formula:**
```
final_score = 0.5 × content_similarity
            + 0.3 × suburb_score
            + 0.2 × preference_alignment
```

The top-N suburbs by `final_score` are returned (configurable 5–20).

**Hard filter**: suburbs outside budget × ±20% are removed before scoring. If this removes
everything (e.g., no price data), the full dataset is used as a fallback.
            """)

        with tab4:
            st.markdown("""
On the Recommendations page you can:
- **Select recommendation mode** (or keep auto-inferred)
- **Adjust all 7 dimension weights** with sliders (they normalise to sum to 1.0 automatically)
- **Type a natural language intent** to let AI set the weights for you
- **Choose number of results** (5–20 suburbs)
- **Generate** runs the full pipeline and shows:
  - Ranked list tab with per-suburb dimension bar chart
  - Dimension breakdown tab for all suburbs
  - Radar chart comparison tab
  - 2-sentence AI explanation per suburb (requires OpenAI key)
            """)

    # ── Step 4 ────────────────────────────────────────────────────────────────
    with st.expander("Step 4 — Agent Review"):
        st.markdown("""
After recommendations are generated, the Agent Review page lets you:
- Review the top recommended suburbs with their key metrics
- Add professional notes and local market knowledge
- Validate AI-generated explanations against your expertise
- Flag suburbs for removal or promotion before presenting to the client

**This is your quality gate** — the platform provides data-driven rankings, but you apply
professional judgment about factors the data can't capture (noise, upcoming developments, etc.)
        """)

    # ── Step 5 ────────────────────────────────────────────────────────────────
    with st.expander("Step 5 — Reports"):
        st.markdown("""
Click **Generate PDF** to create a presentation-ready report containing:
- **Executive summary** — top suburbs, engine used, key metrics
- **Client profile** — financial capacity, goals, preferences
- **Detailed recommendations** — metrics table + AI analysis per suburb
- **Disclaimer** — standard property investment disclaimer

**Export formats:**
- PDF (reportlab) — client presentations
- CSV — raw recommendation data for further analysis
- JSON — full AI analysis data

**Note:** PDF generation requires the analysis to be complete (Steps 1–3 done).
        """)

    # ── AI Assistant ──────────────────────────────────────────────────────────
    with st.expander("AI Assistant — How to get the most out of it"):
        col1, col2 = st.columns([3, 2])
        with col1:
            st.markdown("""
The AI Assistant (accessible from the sidebar) has full knowledge of:
- How every part of the platform works
- Your active client profile
- The loaded suburb dataset (column names, price range, suburb count)
- All recommendations with dimension scores

**Powerful questions to ask:**
- *"Why was [suburb] ranked first? Which dimensions drove it?"*
- *"Which suburbs have the best safety + school combination?"*
- *"My client's budget changed to $750k. How does that affect the rankings?"*
- *"Which dimension scores are based on proxy data and how reliable are they?"*
- *"Explain how the affordability score is calculated when Median Price is missing"*
- *"What are the investment risks for the top 3 suburbs?"*
- *"Compare transport scores across all recommended suburbs"*

**Multi-turn conversation**: the assistant remembers the last 12 messages in the conversation,
so you can ask follow-up questions without repeating context.

**Suggested prompts** appear at the top of the chat page — click any to instantly ask it.
            """)
        with col2:
            st.info("""
**The assistant knows:**
- The 7 scoring dimensions and their data sources
- Mode weights (Home Buyer / Family / Young Professional / Investor)
- The cosine similarity + suburb score + preference alignment formula
- What data quality 'real' vs 'proxy' vs 'none' means
- Your specific client's profile and budget
- The actual suburb scores for every recommendation
            """)

    # ── Session persistence ───────────────────────────────────────────────────
    with st.expander("Session Persistence — Surviving browser refreshes"):
        st.markdown("""
**Your session is automatically saved to disk** after every major action (profile created,
data uploaded, recommendations generated).

**How it works:**
1. When you first open the app, a unique session ID is generated and stored in the URL (e.g., `?sid=abc123`)
2. Every time you save a profile, upload data, or generate recommendations, the state is written to a local file
3. If you refresh or reopen the app with the same URL, the session is automatically restored

**What is saved:**
- Customer profile
- Suburb dataset
- Recommendations (including dimension scores)
- Workflow progress flags (profile_generated, data_uploaded, analysis_complete)

**What is NOT saved:**
- The ML model object (needs re-training if you restart)
- API keys (always entered fresh for security)
- Chat history

**To start a fresh session:** use the Reset button in the sidebar, or open the app without the `?sid=` parameter.

**Session files** are automatically cleaned up after 7 days.
        """)

    # ── Troubleshooting ───────────────────────────────────────────────────────
    with st.expander("Troubleshooting"):
        st.markdown("""
**"No recommendations available" in Agent Review**
→ Complete Step 3 (Recommendations) first.

**Dimension bars are all grey**
→ The dataset has no matching columns for that dimension. Fetch more data sources in Step 2.

**Affordability shows proxy data (orange)**
→ Median Price column is missing from the dataset. The score is estimated from SEIFA deciles — less reliable.

**Hard filter removed all suburbs**
→ The client's budget range doesn't match any suburb's Median Price. The system falls back to the full dataset.
   Check the budget in the client profile and whether Median Price data is available.

**PDF generation error**
→ Ensure analysis is complete. If a specific suburb has None values for price/yield, the PDF generator handles it gracefully after the recent fix.

**Data merge produced fewer suburbs than expected**
→ Merge uses suburb name + state as the join key. Spelling variations between sources will cause mismatches.
   Check suburb names are consistent across your data files.

**AI Assistant not responding**
→ Check your OpenAI API key is entered in the sidebar and has available credits.

**Session not restoring after refresh**
→ The URL must contain `?sid=your_session_id`. If the URL is clean (no ?sid), a new session starts.
        """)

    # ── Best practices ────────────────────────────────────────────────────────
    with st.expander("Best Practices"):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("""
**For better recommendations:**
- Always include Median Price data — it enables the affordability dimension and hard filter
- Upload data for multiple sources so all 7 dimensions have real data
- Be explicit in the discovery doc: "school quality is high priority" → system picks Family mode
- Use the natural language intent field when your client has unusual requirements

**For client presentations:**
- Use Agent Review to add local market context the data doesn't capture
- Explain what each colour in the dimension bars means
- Highlight when scores are based on proxy data (orange) — set appropriate expectations
            """)
        with col2:
            st.markdown("""
**Data quality checks:**
- Before running recommendations, check the Data Coverage expander on the Recommendations page
  — it shows how many source columns are available per dimension
- Suburbs missing Median Price will have an affordability score based on SEIFA only
- A score of exactly 0.5 always means "no data" for that dimension — not a neutral market

**Workflow tips:**
- You can regenerate recommendations with different weights without re-uploading data
- The NL intent field ("safe suburbs near CBD") is the fastest way to reweight dimensions
- Save your PDF immediately after generating — reports are not auto-saved
            """)

    st.markdown("---")

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Start with Customer Profile", type="primary", use_container_width=True):
            st.session_state.current_page = 'customer_profile'
            st.rerun()
    with col2:
        if st.button("Go to Data Import", use_container_width=True):
            st.session_state.current_page = 'data_upload'
            st.rerun()
    with col3:
        if st.button("Open AI Assistant", use_container_width=True):
            st.session_state.current_page = 'ai_chat'
            st.rerun()
