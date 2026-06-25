# Pydantic AI Deep Research Agent with Gradio Dashboard

This is a **Deep Research Agent** built using the **Pydantic AI** framework, OpenAI's **gpt-5-mini** model, and **DuckDuckGo Search**. It is designed to perform multi-step deep web research on any stock ticker or general research topic, synthesize key findings, and output a comprehensive, structured markdown report with citations.

---

## 🌟 Key Features

1. **Intent & Entity Resolution**: Recognizes if the user input is a stock ticker (e.g. `NVDA`) or a general topic (e.g. `Solid state batteries`). Resolves tickers to company names and context.
2. **Angle Generation**: Conducts an initial discovery search, then dynamically plans 3-4 distinct and non-overlapping research angles (e.g., SWOT, Competition, Financial Performance, Guidance).
3. **Parallel Deep Dives**: Executes searches for all research angles concurrently.
4. **Targeted Web Scraping**: Fetches and cleans webpage text for top sources to extract precise facts, figures, and claims.
5. **Citations & Credibility Tracking**: Identifies primary financial sources (SEC filings, corporate Investor Relations, official releases) and lists citations (URL + title) for every claim.
6. **Report Synthesis**: Synthesizes all information into a professional report containing:
   - Executive Summary
   - Key Findings per angle
   - Cited Evidence Bullets
   - Risks, Uncertainties, and Conflicting Information
   - "What to Watch Next" Watchlist
7. **Transparent Dashboard UI**: Uses a tabbed Gradio dashboard to show the final report, intent resolution results, generated angles, and gathered sources.

---

## 🚀 Easy Step-by-Step Setup

Follow these steps to run the agent locally:

### Step 1: Navigate to the Directory
Ensure you are in the project folder containing `app.py`:
```bash
cd "c:\Users\harsh\Documents\Vibe Coding\Pydantic"
```

### Step 2: Create a Virtual Environment (Recommended)
```bash
# On Windows
python -m venv venv
```

### Step 3: Activate the Virtual Environment
```bash
# On Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# On Windows (Command Prompt)
.\venv\Scripts\activate.bat

# On macOS/Linux
source venv/bin/activate
```

### Step 4: Install Dependencies
Install the required python packages, including the new scraping and search libraries:
```bash
pip install -r requirements.txt
```

### Step 5: Configure Your OpenAI API Key
Open your `.env` file and configure your API key:
```env
OPENAI_API_KEY=sk-proj-...
```

### Step 6: Start the Application
Run the python app server:
```bash
python app.py
```

### Step 7: Access the Dashboard
Open your browser and navigate to:
```
http://127.0.0.1:7860
```
- Enter your query (e.g. `NVDA` or `Latest advances in fusion energy`).
- Click **Run Research**.
- Monitor progress in the **Status** indicator.
- Review the generated report in the **Research Report** tab.
- Inspect parsed metadata and full source links in the **Deep Research Logs** tab!
