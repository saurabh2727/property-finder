import streamlit as st
import json
from openai import OpenAI

# ── App knowledge base injected into every system prompt ─────────────────────

APP_KNOWLEDGE = """
## Property Insight Platform — Complete System Reference

### What this app does
A suburb recommendation engine for Australian buyer's agents. Agents upload a client discovery
document, import market data from multiple sources, run the Hybrid Recommender, and generate
professional PDF reports for client presentations.

### Full Workflow (5 steps)
1. **Customer Profile** — Upload a PDF/Word/TXT discovery questionnaire OR fill out a form.
   AI (GPT-4o) extracts: financial profile, investment goals, property preferences, lifestyle factors,
   risk tolerance, preferred suburbs, and budget range.

2. **Data Import** — Fetch or upload suburb data from up to 18 enrichment sources:
   - Core price/yield: HtAG CSV upload, Domain API, NSW/VIC/QLD government sales data
   - Demographics: ABS Census (SA2 level), ABS SEIFA (socioeconomic index), ABS ERP (population)
   - Amenities: OpenStreetMap (cafes, parks, supermarkets), Walkscore API, transport stops
   - Risk: flood risk (BOM/PDNA), bushfire risk
   - Education: ACARA school profiles (ICSEA, NAPLAN)
   - Employment: ABS Labour Force data
   - Building: ABS building approvals (pipeline supply)
   All sources are merged into a single suburb-level DataFrame keyed on suburb name + state.

3. **Recommendations** — Hybrid Recommender runs automatically:
   - Step 1: Suburb Intelligence Layer scores every suburb on 7 dimensions (0–1)
   - Step 2: Hard filter on budget (±20% buffer)
   - Step 3: Mode-based or custom dimension weights
   - Step 4: Weighted suburb score (0–1)
   - Step 5: Cosine similarity between user preference vector and suburb dimension vector
   - Step 6: Preference alignment score (budget fit + preferred suburb bonus)
   - Step 7: Final score = 0.5 × cosine_sim + 0.3 × suburb_score + 0.2 × preference_alignment
   - Top-N suburbs returned (configurable 5–20)

4. **Agent Review** — Agent validates, annotates, and can re-rank recommendations before presenting.

5. **Reports** — Generate professional PDF with executive summary, client profile, suburb details,
   dimension breakdown charts, and disclaimer.

### The 7 Suburb Dimensions (Suburb Intelligence Layer)
Each dimension is normalized 0–1 (higher = better for the buyer):

| Dimension     | Key data columns                                                              |
|---------------|-------------------------------------------------------------------------------|
| Affordability | Median Price, median_rent_weekly (lower price = higher score). Proxy: SEIFA IRSD/IRSAD |
| Schools       | school_quality_score, ICSEA median, NAPLAN mean score, school count           |
| Safety (Crime)| crime_risk_score, crime_incidents_per_1000 (lower crime = higher score)       |
| Transport     | transit_score, train/bus/tram stop counts, Distance to CBD (negative)         |
| Lifestyle     | amenity_score, walkability, cafe/park/restaurant/supermarket counts           |
| Employment    | employment_score, labour force participation rate, unemployment rate (neg)    |
| Investment    | SEIFA IRSAD decile, pop growth 5yr, 10yr annual growth, rental yield. Negative: vacancy rate, flood/bushfire risk |

Data quality per dimension is tracked: 'real' (primary data present) | 'proxy' (inferred from SEIFA/income) | 'none' (0.5 neutral score used).

### Recommendation Modes & Default Weights
Modes are auto-inferred from the client profile but can be overridden:

| Mode               | Affordability | Schools | Safety | Transport | Lifestyle | Employment | Investment |
|--------------------|--------------|---------|--------|-----------|-----------|------------|------------|
| Home Buyer         | 25%          | 20%     | 20%    | 15%       | 10%       | 10%        | 0%         |
| Family             | 15%          | 35%     | 25%    | 10%       | 10%       | 5%         | 0%         |
| Young Professional | 20%          | 5%      | 15%    | 25%       | 25%       | 10%        | 0%         |
| Investor – Growth  | 5%           | 5%      | 10%    | 10%       | 5%        | 15%        | 50%        |
| Investor – Yield   | 10%          | 5%      | 10%    | 10%       | 5%        | 20%        | 40%        |

Mode inference rules:
- "growth" in primary_purpose + high risk → Investor - Growth
- "rental/income/tax" in purpose → Investor - Yield
- lifestyle.school_quality == "high" → Family
- lifestyle.transport_access == "high" → Young Professional
- Default → Home Buyer

### Natural Language Intent (AI weight extraction)
Users can type "I want safe suburbs near CBD with good schools" and the system calls GPT to
convert this into 7 dimension weights (summing to 1.0), which override the mode weights.

### Scoring transparency
Each recommended suburb shows:
- A horizontal bar chart with colour-coded dimension scores:
  - Green (≥0.65): strong
  - Yellow (0.40–0.65): moderate
  - Red (<0.40): weak
  - Orange/striped: proxy data (SEIFA-inferred, less reliable)
  - Grey: no data available (score defaulted to 0.5 neutral)
- final_score, suburb_score, content_similarity, preference_alignment
- AI-generated 2-sentence explanation per suburb (if OpenAI key available)

### Key limitations to be honest about
- Affordability proxy (SEIFA) is a weak signal when Median Price data is missing
- Scores are relative within the loaded dataset — not absolute national benchmarks
- Historical growth (10yr) may not predict future performance
- Crime, flood, and bushfire data quality varies by state
- The ML model (PropertyRecommendationEngine) requires sufficient training data; may not be trained
"""

# ── Suggestive prompt groups ──────────────────────────────────────────────────

SUGGESTED_PROMPTS = {
    "Understanding Results": [
        "Why was the top suburb ranked #1? What drove its score?",
        "Which dimension scores are based on proxy data and how reliable are they?",
        "Explain the difference between suburb_score and final_score",
        "Which suburbs have the strongest investment dimension and why?",
    ],
    "Client Scenarios": [
        "My client wants high-growth suburbs under $700k — what does the data say?",
        "If my client prioritises school quality and safety, which suburbs rank highest?",
        "My client is a young professional who commutes — what are the best suburbs?",
        "Compare the top 3 suburbs side by side for a family buyer",
    ],
    "Data & Methodology": [
        "What data sources are loaded and which key columns do we have?",
        "Which suburbs are missing price data and how does that affect their scores?",
        "How does the affordability score work when Median Price is not available?",
        "What is the hard budget filter and how many suburbs were removed?",
    ],
    "Strategy": [
        "What are the risks of the top recommended suburb?",
        "Are there any high-yield suburbs I might be overlooking in the data?",
        "Which suburbs have improving employment and population trends?",
        "What would change if I increased the investment weight to 50%?",
    ],
}


# ── MCPAgent ──────────────────────────────────────────────────────────────────

class MCPAgent:
    def __init__(self, api_key=None):
        user_api_key = api_key or st.session_state.get('user_openai_api_key')
        if not user_api_key:
            raise ValueError("OpenAI API key not found. Please enter your API key in the sidebar.")
        self.client = OpenAI(api_key=user_api_key)

    def _build_session_context(self) -> str:
        """Build a compact, data-rich context string from current session state."""
        lines = []

        # Customer profile
        profile = st.session_state.get('customer_profile', {})
        if profile:
            goals = profile.get('investment_goals', {})
            prefs = profile.get('property_preferences', {})
            fin   = profile.get('financial_profile', {})
            lifestyle = profile.get('lifestyle_factors', {})
            lines.append("### Active Client Profile")
            lines.append(f"- Purpose: {goals.get('primary_purpose', 'not specified')}")
            lines.append(f"- Risk: {goals.get('risk_tolerance', 'not specified')}")
            lines.append(f"- Timeline: {goals.get('investment_timeline', 'not specified')}")
            lines.append(f"- Budget: {prefs.get('price_range', {}).get('min', '?')} – {prefs.get('price_range', {}).get('max', '?')}")
            lines.append(f"- Preferred suburbs: {prefs.get('preferred_suburbs', [])}")
            lines.append(f"- Property types: {prefs.get('property_types', [])}")
            lines.append(f"- School quality priority: {lifestyle.get('school_quality', 'not specified')}")
            lines.append(f"- Transport priority: {lifestyle.get('transport_access', 'not specified')}")
            lines.append(f"- Income: {fin.get('annual_income', 'N/A')}, Borrowing: {fin.get('loan_capacity', 'N/A')}")
        else:
            lines.append("### Client Profile: NOT YET CREATED")

        # Suburb data
        suburb_data = st.session_state.get('suburb_data')
        if suburb_data is not None:
            cols = suburb_data.columns.tolist()
            lines.append(f"\n### Suburb Dataset: {len(suburb_data)} suburbs")
            lines.append(f"- Columns ({len(cols)}): {', '.join(cols[:40])}")
            has_price = 'Median Price' in cols
            has_yield = 'Rental Yield on Houses' in cols
            has_growth = '10 yr Avg. Annual Growth' in cols
            lines.append(f"- Has price data: {has_price}, yield: {has_yield}, growth: {has_growth}")
            if has_price:
                import pandas as pd
                prices = pd.to_numeric(suburb_data['Median Price'], errors='coerce').dropna()
                if len(prices):
                    lines.append(f"- Price range: ${prices.min():,.0f} – ${prices.max():,.0f}, median ${prices.median():,.0f}")
        else:
            lines.append("\n### Suburb Data: NOT YET UPLOADED")

        # Recommendations
        recs = st.session_state.get('recommendations')
        if recs is not None:
            primary = None
            if isinstance(recs, dict):
                primary = recs.get('primary_recommendations')
            if primary is not None and not primary.empty:
                lines.append(f"\n### Recommendations: {len(primary)} suburbs ranked")
                lines.append("Top 10 recommendations:")
                suburb_col = 'Suburb' if 'Suburb' in primary.columns else primary.columns[0]
                for i, (_, row) in enumerate(primary.head(10).iterrows(), 1):
                    name = row.get(suburb_col, f'Suburb {i}')
                    score = row.get('final_score', row.get('AI_Score', 'N/A'))
                    price = row.get('Median Price', 'N/A')
                    yld   = row.get('Rental Yield on Houses', 'N/A')
                    growth = row.get('10 yr Avg. Annual Growth', 'N/A')
                    mode_used = recs.get('mode_used', '')

                    # Include dimension scores if available
                    dim_scores = {}
                    for dim in ['affordability', 'schools', 'crime', 'transport', 'lifestyle', 'employment', 'investment']:
                        col = f'{dim}_dim_score'
                        if col in primary.columns:
                            dim_scores[dim] = round(float(row.get(col, 0.5)), 2)

                    dim_str = ', '.join(f"{k}={v}" for k, v in dim_scores.items()) if dim_scores else ''
                    lines.append(f"  {i}. {name} | score={score} | price={price} | yield={yld}% | growth={growth}% | {dim_str}")

                lines.append(f"- Mode used: {recs.get('mode', recs.get('mode_used', 'unknown'))}")
                lines.append(f"- Weights: {recs.get('weights_used', {})}")
            else:
                lines.append("\n### Recommendations: GENERATED (no primary_recommendations DataFrame found)")
        else:
            lines.append("\n### Recommendations: NOT YET GENERATED")

        return '\n'.join(lines)

    def process_query(self, query: str, history: list) -> str:
        """Process a user query with full session context and conversation history."""
        try:
            session_context = self._build_session_context()

            system_prompt = f"""{APP_KNOWLEDGE}

---

## Current Session State
{session_context}

---

## Your behaviour rules
- You are the AI assistant embedded in this Property Insight platform.
- You have full knowledge of how the app works (see system reference above).
- Always ground your answers in the actual data shown in "Current Session State".
- When asked about a specific suburb's score, refer to its dimension scores.
- When data is missing, say so clearly and suggest what step to complete next.
- Be concise but specific — property agents are busy professionals.
- For "what if" questions (e.g., budget change), reason through the scoring logic.
- Never make up suburb data that isn't in the session state.
- If asked how something works, explain the relevant part of the architecture above.
"""

            # Build messages: system + last 12 turns + new query
            messages = [{"role": "system", "content": system_prompt}]
            for msg in history[-12:]:
                messages.append({"role": msg['role'], "content": msg['content']})
            messages.append({"role": "user", "content": query})

            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=messages,
                temperature=0.5,
                max_tokens=1200,
            )
            return response.choices[0].message.content

        except Exception as e:
            return f"I encountered an error: {str(e)}. Please try again."


# ── NaturalLanguageInterface ──────────────────────────────────────────────────

class NaturalLanguageInterface:
    def __init__(self):
        self.agent = None
        if st.session_state.get('user_openai_api_key'):
            try:
                self.agent = MCPAgent()
            except Exception:
                pass

    def render_enhanced_chat_interface(self):
        """Render ChatGPT-like interface with suggestive prompts."""

        if not self.agent:
            st.warning("Please enter your OpenAI API key in the sidebar to use the AI Assistant.")
            st.info("Get your API key at: https://platform.openai.com/api-keys")
            return

        st.title("AI Property Assistant")
        st.caption("Ask anything about your analysis — the assistant knows your client's profile, loaded data, and recommendations.")

        # ── Suggested prompts (shown when chat is empty or on request) ────────
        show_suggestions = (
            'chat_history' not in st.session_state
            or len(st.session_state.get('chat_history', [])) <= 1
        )

        if not show_suggestions:
            with st.expander("💡 Suggested questions", expanded=False):
                _render_suggested_prompts()
        else:
            st.markdown("#### 💡 Try asking...")
            _render_suggested_prompts()
            st.markdown("---")

        # ── Initialize chat history ───────────────────────────────────────────
        if 'chat_history' not in st.session_state:
            profile = st.session_state.get('customer_profile', {})
            recs    = st.session_state.get('recommendations')
            data    = st.session_state.get('suburb_data')

            status_lines = []
            if profile:
                purpose = profile.get('investment_goals', {}).get('primary_purpose', '')
                budget  = profile.get('property_preferences', {}).get('price_range', {})
                status_lines.append(f"**Client profile loaded** — purpose: {purpose or 'not specified'}, budget: {budget.get('min','?')}–{budget.get('max','?')}")
            else:
                status_lines.append("**No client profile yet** — go to Customer Profile to get started")

            if data is not None:
                status_lines.append(f"**{len(data)} suburbs loaded** in the dataset")
            else:
                status_lines.append("**No suburb data yet** — go to Data Import to fetch data")

            if recs is not None:
                primary = recs.get('primary_recommendations') if isinstance(recs, dict) else None
                count = len(primary) if primary is not None else '?'
                status_lines.append(f"**{count} recommendations available** — ask me about any of them")
            else:
                status_lines.append("**No recommendations yet** — go to Recommendations to run the analysis")

            welcome = (
                "Hi! I'm your property analysis assistant. I have full access to your session data "
                "and know exactly how this platform works.\n\n"
                + "\n".join(f"- {l}" for l in status_lines)
                + "\n\nAsk me anything — about specific suburbs, how scores are calculated, "
                "what your client's best options are, or any 'what if' scenarios."
            )
            st.session_state.chat_history = [{'role': 'assistant', 'content': welcome}]

        # ── Display history ───────────────────────────────────────────────────
        for idx, message in enumerate(st.session_state.chat_history):
            with st.chat_message(message['role']):
                if idx == 0 and message['role'] == 'assistant':
                    st.markdown(message['content'])
                else:
                    st.markdown(message['content'])

        # ── Chat input ────────────────────────────────────────────────────────
        # Handle pre-filled prompt from suggested prompt buttons
        prefill = st.session_state.pop('_chat_prefill', None)

        prompt = st.chat_input(
            "Ask about your analysis, client profile, or any suburb...",
            key="main_chat_input",
        )
        if prefill and not prompt:
            prompt = prefill

        if prompt:
            st.session_state.chat_history.append({'role': 'user', 'content': prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    # Pass history (excluding the message we just appended)
                    history_for_api = st.session_state.chat_history[:-1]
                    reply = self.agent.process_query(prompt, history_for_api)
                    st.session_state.chat_history.append({'role': 'assistant', 'content': reply})
                    st.markdown(reply)


def _render_suggested_prompts():
    """Render clickable suggested prompt buttons grouped by category."""
    for category, prompts in SUGGESTED_PROMPTS.items():
        st.markdown(f"**{category}**")
        cols = st.columns(2)
        for i, p in enumerate(prompts):
            with cols[i % 2]:
                if st.button(p, key=f"suggest_{category}_{i}", use_container_width=True):
                    st.session_state['_chat_prefill'] = p
                    st.rerun()
        st.markdown("")


def render_chat_page():
    """Render the AI assistant chat page."""
    nl_interface = NaturalLanguageInterface()
    nl_interface.render_enhanced_chat_interface()
