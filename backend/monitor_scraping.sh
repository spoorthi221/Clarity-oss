#!/bin/bash
# Monitor data ingestion progress

echo "=========================================="
echo "CLARITY DATA INGESTION MONITOR"
echo "=========================================="
echo ""

# Check if processes are running
echo "📊 BACKGROUND PROCESSES:"
ps aux | grep "run_ingestion.py" | grep -v grep || echo "  No scraping processes running"
echo ""

# NSE Data Stats
echo "📈 NSE DATA:"
if [ -f "ingestion/data/nse/scraping_stats.json" ]; then
    cat ingestion/data/nse/scraping_stats.json
else
    echo "  No stats yet"
fi
echo ""

# NSE File Counts
echo "📁 NSE FILES:"
if [ -d "ingestion/data/nse" ]; then
    wc -l ingestion/data/nse/*.jsonl 2>/dev/null || echo "  No files yet"
else
    echo "  Directory doesn't exist"
fi
echo ""

# News Data Stats
echo "📰 NEWS DATA:"
if [ -f "ingestion/data/news/scraping_stats.json" ]; then
    cat ingestion/data/news/scraping_stats.json
else
    echo "  No stats yet"
fi
echo ""

# News File Counts
echo "📁 NEWS FILES:"
if [ -d "ingestion/data/news" ]; then
    wc -l ingestion/data/news/*.jsonl 2>/dev/null || echo "  No files yet"
else
    echo "  Directory doesn't exist"
fi
echo ""

# Recent Log Activity
echo "📝 RECENT NSE LOG (last 10 lines):"
if [ -f "logs/nse_full_scrape.log" ]; then
    tail -10 logs/nse_full_scrape.log
else
    echo "  No log file yet"
fi
echo ""

echo "📝 RECENT NEWS LOG (last 10 lines):"
if [ -f "logs/news_full_scrape.log" ]; then
    tail -10 logs/news_full_scrape.log
else
    echo "  No log file yet"
fi
echo ""

echo "=========================================="
echo "To check logs: tail -f logs/nse_full_scrape.log"
echo "To check logs: tail -f logs/news_full_scrape.log"
echo "=========================================="
