# 🇺🇸 US Immigration Q&A Bot
A free, open-source AI bot that answers US visa and immigration questions
using official government sources (USCIS, travel.state.gov, ACLU).

## What This Bot Does
- Answers visa eligibility questions (H1B, F1, Green Card, etc.)
- Explains complex scenarios (job loss on H1B, marriage adjustment, overstay)
- Explains your rights (what ICE can/can't do, ACLU protections)
- Always cites the official source it used to answer

## How It Works (Plain English)
1. Scraper pulls content from USCIS.gov, travel.state.gov, ACLU
2. Content is split into small chunks (~500 words each)
3. Each chunk is converted to a "vector" (a list of numbers representing meaning)
4. Vectors are stored in a local database (Chroma)
5. When you ask a question, your question becomes a vector too
6. The bot finds the most similar chunks to your question
7. Those chunks + your question are sent to the LLM (Llama 3.3 via Groq)
8. The LLM reads the chunks and writes a clear answer

## Tech Stack (All Free)
| Tool | Purpose |
|------|---------|
| Python 3.11+ | Main language |
| Groq API | Free LLM hosting (Llama 3.3 70B) |
| sentence-transformers | Local embeddings (no API needed) |
| ChromaDB | Local vector database |
| Streamlit | Web chat UI |
| BeautifulSoup4 | Web scraper |
| Rich | Pretty terminal output |

---

## Setup Guide (Windows)

### Step 1: Install Python
Download from https://python.org/downloads (get 3.11 or 3.12)
During install, CHECK "Add Python to PATH"

### Step 2: Get a Free Groq API Key
1. Go to https://console.groq.com
2. Sign up (free, no card needed)
3. Go to API Keys → Create API Key
4. Copy the key

### Step 3: Set Up the Project
Open Command Prompt or VS Code terminal:

```bash
# Navigate into the project folder
cd C:\Projects\immigration-bot

# Create a virtual environment (isolates your project's packages)
python -m venv venv

# Activate it (you must do this every time you open a new terminal)
venv\Scripts\activate

# Install all dependencies
python -m pip install -r requirements.txt
```

> **Windows tip:** If `pip` gives "Access Denied", always use `python -m pip` instead.
> If you get a PowerShell execution policy error, run:
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`

### Step 4: Create Your .env File
Copy `.env.example` to `.env` and fill in your Groq API key:
```
GROQ_API_KEY=gsk_your_key_here
```

### Step 5: Scrape the Data (do this once)
```bash
python scripts/scraper.py
```
This pulls content from USCIS, travel.state.gov, and ACLU.
Takes about 2-3 minutes. You'll see progress in the terminal.

### Step 6: Build the Vector Index (do this once after scraping)
```bash
python scripts/build_index.py
```
This converts all scraped text into vectors and saves them locally.
Takes about 3-5 minutes. Downloads an 80MB model on first run.

### Step 7: Launch the Web UI ⭐
```bash
python -m streamlit run app.py
```
Your browser will open automatically at **http://localhost:8501**

You will see:
- A chat interface with suggestion chips to get started
- A sidebar showing which sources were used for each answer
- A question counter and docs indexed count

> **First time only:** Streamlit will ask for your email — just press Enter to skip.

---

### Alternative: Terminal Chat (no browser)
If you prefer the terminal instead of the browser UI:
```bash
python chat.py
```

---

## Project Structure
```
immigration-bot/
├── README.md              # This file
├── requirements.txt       # All Python packages needed
├── .env.example           # Template for your API keys
├── .env                   # Your actual keys (never commit this!)
├── .gitignore             # Tells git to ignore .env and data files
├── app.py                 # Web UI — RUN THIS for the browser interface
├── chat.py                # Terminal chat interface
├── scripts/
│   ├── scraper.py         # Pulls content from government sites
│   └── build_index.py     # Builds the vector database
├── data/                  # Scraped content stored here (auto-created)
└── vectorstore/           # Chroma vector DB stored here (auto-created)
```

---

## Every Day Usage
Once set up, you only need 2 commands each time:
```bash
# 1. Activate your virtual environment
venv\Scripts\activate

# 2. Launch the app
python -m streamlit run app.py
```

---

## Re-scrape to Get Fresh Data
USCIS updates policies regularly. Re-run these monthly to stay current:
```bash
python scripts/scraper.py
python scripts/build_index.py
```

---

## Common Errors and Fixes

| Error | Fix |
|-------|-----|
| `Access Denied` on pip | Use `python -m pip install ...` instead |
| `model_decommissioned` | Model name changed — check Groq docs for latest |
| `Vector index not found` | Run `build_index.py` before `app.py` |
| `GROQ_API_KEY not found` | Make sure `.env` file exists with your key |
| PowerShell script blocked | Run `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` |
| Streamlit asks for email | Just press Enter to skip |

---

## Example Questions to Try
- "What is the H1B visa and who qualifies?"
- "I lost my job on H1B, what are my options?"
- "Can I work while my green card is pending?"
- "What rights do I have if ICE comes to my door?"
- "What's the difference between H4 and H4 EAD?"
- "My F1 OPT is expiring, what should I do?"
- "How do I apply for a green card through marriage?"
- "What is the 60-day grace period for H1B?"

---

## Important Disclaimer
This bot provides general information only and is NOT legal advice.
Always consult a qualified immigration attorney for your specific situation.
In an emergency contact the ACLU at 1-800-354-0365.