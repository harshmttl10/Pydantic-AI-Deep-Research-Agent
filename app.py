import os
import asyncio
import gradio as gr
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from pydantic_ai import Agent
import httpx
from bs4 import BeautifulSoup
from ddgs import DDGS

# Load environment variables from .env
load_dotenv()

# ==========================================
# 1. Pydantic Models for Structured Outputs
# ==========================================

class QueryResolution(BaseModel):
    is_ticker: bool = Field(description="True if the input is a stock ticker (e.g. NVDA, AAPL, MSFT), False otherwise.")
    resolved_name: str = Field(description="The resolved name of the company if it's a ticker, or the main search query if it is a general question.")
    context: str = Field(description="Context about the resolved name (e.g. industries, sectors, key products, key topics of interest).")

class ResearchAngle(BaseModel):
    angle_name: str = Field(description="Short descriptive name of the research angle (e.g., SWOT Analysis, Competition, Q3 Financials).")
    search_query: str = Field(description="A highly targeted search query to find information about this angle on DuckDuckGo.")

class ResearchAngles(BaseModel):
    angles: list[ResearchAngle] = Field(description="Exactly 3 to 4 distinct, highly relevant, and non-overlapping research angles.")

class ExtractedClaim(BaseModel):
    claim: str = Field(description="A key fact, number, statistic, or claim extracted from the content.")
    supporting_source_title: str = Field(description="The title of the source where this claim was found.")
    supporting_source_url: str = Field(description="The URL of the source where this claim was found.")
    is_financial_primary: bool = Field(description="True if this is direct from official earnings releases, SEC filings (e.g., 10-K, 10-Q), or corporate Investor Relations websites.")

class AngleExtraction(BaseModel):
    angle: str
    claims: list[ExtractedClaim] = Field(description="List of extracted facts, claims, and figures for this angle.")

# ==========================================
# 2. Agent Configurations
# ==========================================

# Intent Detection Agent
intent_agent = Agent(
    'openai:gpt-5-mini',
    output_type=QueryResolution,
    system_prompt=(
        "You are an intent detection expert. Analyze the user's input and determine if it's a stock ticker (e.g., NVDA, AAPL, TSLA) "
        "or a general research query. Resolve the ticker to the official company name and provide concise context."
    )
)

# Angle Generator Agent
angle_agent = Agent(
    'openai:gpt-5-mini',
    output_type=ResearchAngles,
    system_prompt=(
        "You are an elite research coordinator. Analyze the search results of the initial discovery search. "
        "Formulate exactly 3 to 4 distinct, highly relevant, and non-overlapping research angles (and search queries) "
        "to perform a deep dive on this subject. "
        "For financial stock queries, angles MUST include: SWOT analysis, financial/stock performance (reputable/primary sources), "
        "competition/market positioning, and latest quarterly results/forward guidance."
    )
)

# Extraction Agent
extraction_agent = Agent(
    'openai:gpt-5-mini',
    output_type=AngleExtraction,
    system_prompt=(
        "You are a meticulous data extractor. Extract key facts, numbers, figures, and claims from the provided search results and page contents "
        "for a specific research angle. For every claim, you must associate it with the correct source title and URL. "
        "Clearly flag if a claim comes from a primary financial source (e.g. Investor Relations, earnings filings, official releases)."
    )
)

# Synthesis Agent
synthesis_agent = Agent(
    'openai:gpt-5-mini',
    system_prompt=(
        "You are a senior analyst. Synthesize the findings from all research angles into a single, comprehensive, and cohesive report. "
        "Use rich formatting (Markdown, headers, tables, lists). "
        "Your report MUST strictly adhere to the following layout:\n"
        "1. Executive Summary\n"
        "2. Key Findings (with sub-sections for each research angle)\n"
        "3. Evidence Bullets with Citations (format: [Source Title](URL) - fact)\n"
        "4. Risks, Uncertainties, and Conflicting Info\n"
        "5. What to Watch Next List\n\n"
        "Prefer primary sources for financials and reputable outlets for news. Keep citations accurate and clear."
    )
)

# ==========================================
# 3. Web Search & Scraping Helpers
# ==========================================

def sync_search(query: str, max_results: int) -> list[dict]:
    """Synchronous DuckDuckGo search utility."""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
            return [
                {
                    "title": r.get("title", "No Title"),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", "")
                }
                for r in results
            ]
    except Exception as e:
        print(f"DDG search error for query '{query}': {e}")
        return []

async def search_ddg_async(query: str, max_results: int = 5) -> list[dict]:
    """Asynchronous wrapper for DuckDuckGo search to prevent blocking the event loop."""
    return await asyncio.to_thread(sync_search, query, max_results)

async def fetch_page_text(url: str) -> str:
    """Fetches a webpage, cleans the HTML, and returns the first 3000 characters of text."""
    if not url:
        return ""
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        }
        async with httpx.AsyncClient(timeout=6.0, headers=headers, follow_redirects=True) as client:
            response = await client.get(url)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, "html.parser")
                # Remove unneeded layout elements
                for s in soup(["script", "style", "nav", "header", "footer", "aside"]):
                    s.decompose()
                # Extract and clean text
                text = soup.get_text(separator=" ")
                text = " ".join(text.split())
                return text[:3000]  # Limit to avoid token limit issues
    except Exception as e:
        print(f"Error fetching page content for {url}: {e}")
    return ""

# ==========================================
# 4. Deep Research Orchestration
# ==========================================

async def run_deep_research(query: str):
    """
    Main orchestration generator that runs the multi-step research process,
    yielding updates to the Gradio frontend at each step.
    """
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key or api_key == "your_openai_api_key_here":
        print("❌ Error: OpenAI API Key not configured.")
        yield (
            "⚠️ Error: Please configure your `OPENAI_API_KEY` in the `.env` file first.",
            "Please configure your API key in the `.env` file to start.",
            None,
            None,
            "No sources gathered."
        )
        return

    # Step 1: Intent & Entity Resolution
    print("\n🔍 [Step 1/5] Analyzing query intent...")
    yield (
        "🚦 **Step 1/5: Analyzing query intent...**",
        "Research in progress...",
        None,
        None,
        "Gathering sources..."
    )
    
    try:
        intent_res = await intent_agent.run(query)
        resolution = intent_res.output
        print(f"   -> Intent determined. Is Ticker: {resolution.is_ticker}, Name: {resolution.resolved_name}")
    except Exception as e:
        print(f"❌ Error during intent detection: {e}")
        yield (
            f"❌ Error during intent detection: {str(e)}",
            "Research failed.",
            None,
            None,
            "No sources gathered."
        )
        return

    # Step 2: Initial Discovery Search
    print(f"\n🌐 [Step 2/5] Running initial discovery search for '{resolution.resolved_name}'...")
    yield (
        f"🚦 **Step 2/5: Running initial discovery search for '{resolution.resolved_name}'...**",
        "Research in progress...",
        resolution.model_dump(),
        None,
        "Gathering sources..."
    )

    discovery_query = resolution.resolved_name
    if resolution.is_ticker:
        discovery_query = f"{resolution.resolved_name} stock performance financials news"
        
    discovery_results = await search_ddg_async(discovery_query, max_results=5)
    print(f"   -> Discovery search completed. Found {len(discovery_results)} initial sources.")
    
    # Step 3: Angle Generation
    print("\n📊 [Step 3/5] Generating research angles...")
    yield (
        "🚦 **Step 3/5: Generating research angles...**",
        "Research in progress...",
        resolution.model_dump(),
        None,
        "Gathering sources..."
    )

    discovery_text = "\n\n".join([
        f"Title: {r['title']}\nURL: {r['url']}\nSnippet: {r['snippet']}"
        for r in discovery_results
    ])
    
    try:
        angle_res = await angle_agent.run(
            f"Subject: {resolution.resolved_name}\nContext: {resolution.context}\nInitial Search Results:\n{discovery_text}"
        )
        angles_data = angle_res.output
        print("   -> Research angles generated:")
        for idx, angle in enumerate(angles_data.angles):
            print(f"      {idx+1}. {angle.angle_name} (Query: '{angle.search_query}')")
    except Exception as e:
        print(f"❌ Error during angle generation: {e}")
        yield (
            f"❌ Error during angle generation: {str(e)}",
            "Research failed.",
            resolution.model_dump(),
            None,
            "No sources gathered."
        )
        return

    # Step 4: Parallel Deep Dives
    print("\n🚀 [Step 4/5] Running deep dives and extracting facts in parallel...")
    yield (
        "🚦 **Step 4/5: Running deep dives and extracting facts in parallel...**",
        "Research in progress...",
        resolution.model_dump(),
        angles_data.model_dump(),
        "Gathering sources..."
    )

    async def process_angle(angle: ResearchAngle) -> AngleExtraction:
        print(f"   -> [Deep Dive] Searching for angle: '{angle.angle_name}'...")
        results = await search_ddg_async(angle.search_query, max_results=4)
        
        # Fetch content for the top 2 results in parallel
        async def fetch_and_combine(res: dict, index: int):
            if index < 2:
                print(f"      -> Scraping page: {res['url'][:50]}...")
                content = await fetch_page_text(res['url'])
                res['content'] = content if content else res['snippet']
            else:
                res['content'] = res['snippet']
            return res
            
        tasks = [fetch_and_combine(r, i) for i, r in enumerate(results)]
        processed_results = await asyncio.gather(*tasks)
        
        # Prepare context for extraction agent
        sources_text = ""
        for i, r in enumerate(processed_results):
            sources_text += (
                f"Source [{i+1}]: {r['title']}\n"
                f"URL: {r['url']}\n"
                f"Content: {r['content']}\n\n"
            )
            
        prompt = (
            f"Angle: {angle.angle_name}\n"
            f"Search Query: {angle.search_query}\n"
            f"Sources:\n{sources_text}"
        )
        
        print(f"      -> Extracting facts for: '{angle.angle_name}'...")
        ext_res = await extraction_agent.run(prompt)
        print(f"      -> Extracted {len(ext_res.output.claims)} facts for: '{angle.angle_name}'")
        return ext_res.output

    # Process all angles concurrently
    angle_tasks = [process_angle(a) for a in angles_data.angles]
    extractions = await asyncio.gather(*angle_tasks)

    # Format sources and claims metadata for display in the sources tab
    sources_md = "## Sources Gathered & Facts Extracted\n\n"
    for ext in extractions:
        sources_md += f"### 📌 Angle: {ext.angle}\n"
        for claim in ext.claims:
            primary_tag = " 🏦 `[Primary Financial Source]`" if claim.is_financial_primary else ""
            sources_md += (
                f"- **Fact**: {claim.claim}{primary_tag}\n"
                f"  - **Source**: [{claim.supporting_source_title}]({claim.supporting_source_url})\n"
            )
        sources_md += "\n---\n"

    # Step 5: Synthesis
    print("\n📝 [Step 5/5] Synthesizing final report...")
    yield (
        "🚦 **Step 5/5: Synthesizing final report...**",
        "Generating final report...",
        resolution.model_dump(),
        angles_data.model_dump(),
        sources_md
    )

    synthesis_context = ""
    for ext in extractions:
        synthesis_context += f"Research Angle: {ext.angle}\n"
        for claim in ext.claims:
            synthesis_context += (
                f"- Fact: {claim.claim}\n"
                f"  Source Title: {claim.supporting_source_title}\n"
                f"  Source URL: {claim.supporting_source_url}\n"
                f"  Is Primary Financial: {claim.is_financial_primary}\n"
            )
        synthesis_context += "\n"

    try:
        synth_res = await synthesis_agent.run(
            f"Subject: {resolution.resolved_name}\nContext: {resolution.context}\nExtracted Facts:\n{synthesis_context}"
        )
        final_report = synth_res.output
        print("✅ Synthesis completed. Final report generated.")
    except Exception as e:
        print(f"❌ Error during report synthesis: {e}")
        yield (
            f"❌ Error during report synthesis: {str(e)}",
            "Research failed.",
            resolution.model_dump(),
            angles_data.model_dump(),
            sources_md
        )
        return

    # Done!
    yield (
        "✅ **Research Complete!**",
        final_report,
        resolution.model_dump(),
        angles_data.model_dump(),
        sources_md
    )

# ==========================================
# 5. Gradio UI Layout
# ==========================================

with gr.Blocks() as demo:
    gr.Markdown(
        """
        # 🕵️‍♂️ Pydantic Deep Research Agent
        ### Driven by OpenAI's `gpt-5-mini` model and multi-step web research.
        
        Enter a stock ticker (e.g., `NVDA`, `AAPL`) or any general topic (e.g., `Solid state batteries commercialization`) to generate a detailed, structured, and fully cited research report.
        """
    )
    
    with gr.Row():
        query_input = gr.Textbox(
            label="Research Topic or Stock Ticker",
            placeholder="Type a ticker (e.g. NVDA) or general query (e.g. Future of fusion energy)...",
            scale=4
        )
        submit_btn = gr.Button("Run Research", variant="primary", scale=1)
        
    status_output = gr.Markdown("### Status: Idle")
    
    with gr.Tabs():
        with gr.Tab("📄 Research Report"):
            report_output = gr.Markdown(value="*Your synthesized report will be shown here...*")
            
        with gr.Tab("🔍 Deep Research Logs"):
            with gr.Row():
                with gr.Column():
                    gr.Markdown("#### Intent Resolution & Entity Context")
                    entity_output = gr.JSON(label="Parsed Intent")
                with gr.Column():
                    gr.Markdown("#### Generated Research Angles")
                    angles_output = gr.JSON(label="Angles & Search Queries")
            
            gr.Markdown("#### Raw Sources & Extracted Claims")
            sources_output = gr.Markdown(value="*Details of search sources and extracted claims will be shown here...*")

    # Connect components
    submit_btn.click(
        fn=run_deep_research,
        inputs=[query_input],
        outputs=[status_output, report_output, entity_output, angles_output, sources_output]
    )
    
    query_input.submit(
        fn=run_deep_research,
        inputs=[query_input],
        outputs=[status_output, report_output, entity_output, angles_output, sources_output]
    )

if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft(), css=".container { max-width: 1000px; margin: auto; padding: 20px; }")
