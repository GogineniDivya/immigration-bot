"""
scraper.py — Pulls immigration content from official government & rights sites.

WHAT THIS FILE TEACHES YOU:
- How to fetch web pages with Python (requests library)
- How to extract clean text from HTML (BeautifulSoup)
- How to save structured data as JSON for later use
- Why we need to "chunk" text for RAG systems

RUN THIS FIRST: python scripts/scraper.py
"""

import requests
import json
import time
import os
from bs4 import BeautifulSoup
from pathlib import Path
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

# Rich console gives us pretty colored output in the terminal
console = Console()

# ---------------------------------------------------------------------------
# SOURCES — All public government and rights organization pages
# We're targeting pages that answer the most common immigration questions.
# ---------------------------------------------------------------------------

SOURCES = [
    # --- USCIS (US Citizenship and Immigration Services) ---
    {
        "url": "https://www.uscis.gov/working-in-the-united-states/h-1b-specialty-occupations",
        "category": "visa_types",
        "title": "H-1B Specialty Occupations"
    },
    {
        "url": "https://www.uscis.gov/working-in-the-united-states/students-and-exchange-visitors/students-and-employment",
        "category": "visa_types",
        "title": "F-1 Students and Employment (OPT/CPT)"
    },
    {
        "url": "https://www.uscis.gov/green-card/green-card-processes-and-procedures/adjustment-of-status",
        "category": "green_card",
        "title": "Adjustment of Status (Green Card)"
    },
    {
        "url": "https://www.uscis.gov/green-card/green-card-eligibility/green-card-for-employment-based-immigrants",
        "category": "green_card",
        "title": "Green Card for Employment-Based Immigrants"
    },
    {
        "url": "https://www.uscis.gov/family/family-of-us-citizens",
        "category": "green_card",
        "title": "Green Card Through Family"
    },
    {
        "url": "https://www.uscis.gov/working-in-the-united-states/temporary-workers/l-1a-intracompany-transferee-executive-or-manager",
        "category": "visa_types",
        "title": "L-1A Intracompany Transferee"
    },
    {
        "url": "https://www.uscis.gov/working-in-the-united-states/temporary-workers/o-1-visa-individuals-with-extraordinary-ability-or-achievement",
        "category": "visa_types",
        "title": "O-1 Extraordinary Ability Visa"
    },
    {
        "url": "https://www.uscis.gov/humanitarian/refugees-and-asylum",
        "category": "humanitarian",
        "title": "Refugees and Asylum"
    },
    {
        "url": "https://www.uscis.gov/citizenship",
        "category": "citizenship",
        "title": "Citizenship and Naturalization"
    },
    {
        "url": "https://www.uscis.gov/employment-authorization",
        "category": "work_authorization",
        "title": "Employment Authorization"
    },
    # --- Travel.state.gov (US State Department — visas) ---
    {
        "url": "https://travel.state.gov/content/travel/en/us-visas/visa-information-resources/all-visa-categories.html",
        "category": "visa_types",
        "title": "All US Visa Categories"
    },
    {
        "url": "https://travel.state.gov/content/travel/en/us-visas/immigrate/the-immigrant-visa-process.html",
        "category": "green_card",
        "title": "The Immigrant Visa Process"
    },
    {
        "url": "https://travel.state.gov/content/travel/en/us-visas/visa-information-resources/visa-denials.html",
        "category": "visa_process",
        "title": "Visa Denials"
    },
    # --- ACLU (American Civil Liberties Union — rights) ---
    {
        "url": "https://www.aclu.org/know-your-rights/immigrants-rights",
        "category": "rights",
        "title": "Immigrant Rights - Know Your Rights"
    },
    {
        "url": "https://www.aclu.org/know-your-rights/encountering-law-enforcement-and-military-troops",
        "category": "rights",
        "title": "Know Your Rights - Encountering Law Enforcement"
    },
    {
        "url": "https://www.aclu.org/know-your-rights/what-do-when-encountering-law-enforcement-questioning",
        "category": "rights",
        "title": "Know Your Rights - Law Enforcement Questioning"
    },
]


def fetch_page(url: str) -> str | None:
    """
    Fetch a single web page and return its HTML content.
    
    We add headers to look like a real browser — some sites block
    requests that don't have a User-Agent header.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }
    try:
        # timeout=15 means give up if the site doesn't respond in 15 seconds
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()  # Raises an error if status is 4xx or 5xx
        return response.text
    except requests.RequestException as e:
        console.print(f"[red]Failed to fetch {url}: {e}[/red]")
        return None


def extract_text(html: str) -> str:
    """
    Extract clean, readable text from raw HTML.
    
    BeautifulSoup parses HTML like a browser would. We remove scripts,
    styles, and navigation elements — we only want the main content text.
    """
    soup = BeautifulSoup(html, "lxml")

    # Remove tags that contain no useful content
    for tag in soup(["script", "style", "nav", "footer", "header",
                     "aside", "form", "button", "iframe"]):
        tag.decompose()  # Removes the tag and its contents entirely

    # Get all text, with newlines between blocks
    text = soup.get_text(separator="\n")

    # Clean up excessive whitespace
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if len(line) > 30]  # Remove very short lines
    clean_text = "\n".join(lines)

    return clean_text


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """
    Split long text into overlapping chunks.
    
    WHY WE CHUNK:
    LLMs have a "context window" — a limit on how much text they can read
    at once. Also, searching for relevant content works better on small,
    focused chunks than giant walls of text.
    
    WHY OVERLAP:
    If a key sentence falls right at the boundary between two chunks,
    overlap ensures it appears in at least one chunk fully.
    
    chunk_size=500: Each chunk is ~500 words
    overlap=50: Each chunk shares ~50 words with the next
    """
    words = text.split()
    chunks = []
    
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        # Move forward by (chunk_size - overlap) so chunks overlap
        start += chunk_size - overlap
    
    return chunks


def scrape_all_sources() -> list[dict]:
    """
    Main function — scrapes all sources and returns structured documents.
    
    Each document in our list looks like:
    {
        "title": "H-1B Specialty Occupations",
        "url": "https://uscis.gov/...",
        "category": "visa_types",
        "chunk_index": 0,
        "total_chunks": 5,
        "content": "The H-1B program allows US employers to..."
    }
    
    This structure is important — we save the URL and title so the bot
    can cite its sources when answering questions.
    """
    all_documents = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        
        task = progress.add_task("Scraping sources...", total=len(SOURCES))

        for source in SOURCES:
            progress.update(task, description=f"Fetching: {source['title']}")
            
            html = fetch_page(source["url"])
            if not html:
                progress.advance(task)
                continue

            text = extract_text(html)
            
            if len(text) < 100:
                console.print(f"[yellow]Skipping {source['title']} — too little content[/yellow]")
                progress.advance(task)
                continue

            chunks = chunk_text(text)
            
            for i, chunk in enumerate(chunks):
                all_documents.append({
                    "title": source["title"],
                    "url": source["url"],
                    "category": source["category"],
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "content": chunk
                })

            console.print(
                f"[green]✓[/green] {source['title']} "
                f"[dim]({len(chunks)} chunks)[/dim]"
            )
            
            # Be polite — wait 1 second between requests so we don't hammer servers
            time.sleep(1)
            progress.advance(task)

    return all_documents


def main():
    console.print("\n[bold blue]🇺🇸 Immigration Bot — Data Scraper[/bold blue]\n")
    console.print("This will scrape USCIS, travel.state.gov, and ACLU.")
    console.print("Takes about 2-3 minutes. Please wait...\n")

    # Create the data directory if it doesn't exist
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)

    documents = scrape_all_sources()

    if not documents:
        console.print("[red]No documents scraped. Check your internet connection.[/red]")
        return

    # Save to JSON file so we don't have to re-scrape every time
    output_path = data_dir / "scraped_content.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(documents, f, indent=2, ensure_ascii=False)

    console.print(f"\n[bold green]✅ Done![/bold green]")
    console.print(f"Scraped [bold]{len(documents)}[/bold] text chunks from {len(SOURCES)} sources")
    console.print(f"Saved to [bold]{output_path}[/bold]")
    console.print("\n[dim]Next step: Run [bold]python scripts/build_index.py[/bold][/dim]")


if __name__ == "__main__":
    main()
