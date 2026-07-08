# Glapiński Watch: Central Bank Text Mining & Macro Analysis

An analytical project that applies Natural Language Processing (NLP) to central bank communication, specifically tracking the semantic shifts in NBP Governor Adam Glapiński's press conferences and plotting them against inflation (CPI).

> **Important Note:** This repository showcases **only my individual contribution** (the entire R/Quarto data analysis, text cleaning, and macro data visualisation framework) to a larger university group assignment. I found it an interesting demonstration of combining Python and R, so I decided to publish it. In the future I will expand the analysis.

### Analysys report
**[Full report with documented R code (report.md)](report.md)**

---

## Project Workflow & Architecture

The system is split into three modular layers: data ingestion, AI-driven speech processing, and text mining analysis (my core domain).

```mermaid
flowchart LR
    A[YouTube Media] -->|yt_dlp| B(src/scraper.py)
    B -->|Audio Cache| C[data/mp3/]
    C --> D(src/transcription.py)
    D -->|WhisperX & PyAnnote| E[data/transkrypcje/]
    
    E --> F[report.qmd R Framework]
    G[data/inflacja.csv] --> F
    
    F -->|Quarto Render| H[report.md GitHub Report]
    F -->|Output Visuals| I[report_files/]
    
    style F fill:#e3f2fd,stroke:#0d47a1,stroke-width:2px
```

## Pipeline components
1. **YouTube scrapper (`src/scraper.py`)**: Automated filtering of Glapiński's conferences out of YouTube and downloading them using `aria2c`.
2. **Transcription (`src/transcription.py`)**: Transcription and diarisation of downloaded audio files.
3. **Analysis (`report.qmd`)**: Text Mining analysis including lemmatisation, manual phrase-mergin and visualising phrase frequency.
