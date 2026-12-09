"""
Content Rewards & Whop Live Campaign Finder
Discovers real-time clipping campaigns, CPM rates, remaining budgets, and briefs
from ContentRewards / Whop Marketplace.
"""

import os
import sys
import json
import re
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional
import requests

DISCOVER_URL = "https://contentrewards.com/discover"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9"
}

def fetch_live_campaigns() -> List[Dict[str, Any]]:
    """Fetches and parses real-time campaigns from the live marketplace feed."""
    r = requests.get(DISCOVER_URL, headers=HEADERS, timeout=15)
    if r.status_code != 200:
        raise RuntimeError(f"Failed to fetch ContentRewards discover page: HTTP {r.status_code}")
    
    chunks = re.findall(r'self\.__next_f\.push\(\[1,\s*"(.*?)"\]\)', r.text)
    full_text = "".join([c.encode('utf-8').decode('unicode-escape', errors='ignore') for c in chunks])
    
    campaigns = []
    seen = set()

    uuid_pattern = re.compile(r'"id":"([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})"')
    for m in uuid_pattern.finditer(full_text):
        cid = m.group(1)
        if cid in seen:
            continue
        
        pos = m.start()
        start_brace = full_text.rfind('{"availableBudgetRaw"', 0, pos)
        if start_brace == -1:
            start_brace = full_text.rfind('{"', 0, pos)
        
        brace_count = 0
        end_brace = -1
        in_string = False
        escape = False
        for i in range(start_brace, len(full_text)):
            ch = full_text[i]
            if escape:
                escape = False
                continue
            if ch == '\\':
                escape = True
                continue
            if ch == '"':
                in_string = not in_string
                continue
            if not in_string:
                if ch == '{':
                    brace_count += 1
                elif ch == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        end_brace = i + 1
                        break
        
        if start_brace != -1 and end_brace != -1:
            obj_str = full_text[start_brace:end_brace]
            clean_str = re.sub(r':\s*"\$undefined"', ': null', obj_str)
            clean_str = re.sub(r':\s*"\$L[a-f0-9]+"', ': null', clean_str)
            try:
                data = json.loads(clean_str)
                if "brand" in data and ("availableBudgetRaw" in data or "budgetTotalRaw" in data):
                    seen.add(cid)
                    campaigns.append(data)
            except Exception:
                pass

    return campaigns

def format_rate(c: Dict[str, Any]) -> str:
    raw = c.get('ratePer1kLabel')
    if raw:
        return raw.replace("$$", "$").replace("â ¦", "").replace("â ©", "").strip()
    p = c.get('payoutSortRaw')
    if p:
        return f"${p:.2f}/1K"
    if c.get('type') == 'pool':
        return "Pool Split"
    return "N/A"

def format_date(ms: Optional[int]) -> str:
    if not ms:
        return "Unknown"
    dt = datetime.fromtimestamp(ms / 1000.0)
    return dt.strftime("%Y-%m-%d %H:%M")

def save_campaign_brief(campaign: Dict[str, Any], output_dir: str = "campaigns") -> str:
    os.makedirs(output_dir, exist_ok=True)
    slug = re.sub(r'[^a-zA-Z0-9_\-]', '_', campaign.get('title', 'campaign').lower())[:40]
    filename = f"{slug}_{campaign['id'][:8]}.json"
    filepath = os.path.join(output_dir, filename)
    
    brief = {
        "id": campaign.get("id"),
        "title": campaign.get("title"),
        "brand": campaign.get("brand"),
        "category": campaign.get("category"),
        "rate_per_1k": format_rate(campaign),
        "max_payout_per_clip": f"${campaign.get('maxPayoutCents', 0) / 100:.2f}" if campaign.get('maxPayoutCents') else "No Cap",
        "available_budget": campaign.get("availableBudgetRaw"),
        "budget_total": campaign.get("budgetTotalRaw"),
        "platforms": campaign.get("platforms", []),
        "requires_application": campaign.get("requiresApplication", False),
        "launched_at": format_date(campaign.get("launchedAtMs")),
        "description": campaign.get("description"),
        "campaign_url": f"https://contentrewards.com/c/campaigns/{campaign.get('id')}",
        "badge_suggestion": f"{campaign.get('brand', 'SPONSOR').upper()} | {format_rate(campaign)}"
    }
    
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(brief, f, indent=2)
    
    return filepath

def main():
    parser = argparse.ArgumentParser(description="Find live Whop & Content Rewards clipping campaigns.")
    parser.add_argument("--newest", action="store_true", help="Sort by most recently launched campaigns")
    parser.add_argument("--top-cpm", action="store_true", help="Sort by highest CPM payout rate")
    parser.add_argument("--top-budget", action="store_true", help="Sort by highest remaining budget")
    parser.add_argument("--filter", type=str, default="", help="Filter campaigns by keyword in title, brand, or brief")
    parser.add_argument("--save-brief", type=str, default="", help="Save detailed brief JSON for a campaign ID or index")
    parser.add_argument("--limit", type=int, default=15, help="Number of campaigns to display (default: 15)")
    args = parser.parse_args()

    print("Fetching live campaigns from Content Rewards...")
    campaigns = fetch_live_campaigns()
    print(f"Total live campaigns discovered: {len(campaigns)}\n")

    if args.filter:
        kw = args.filter.lower()
        campaigns = [c for c in campaigns if kw in c.get('title', '').lower() or kw in c.get('brand', '').lower() or kw in c.get('description', '').lower()]
        print(f"Filtered by '{args.filter}': {len(campaigns)} campaigns match.\n")

    if args.top_cpm:
        campaigns.sort(key=lambda c: float(c.get('payoutSortRaw') or 0), reverse=True)
    elif args.top_budget:
        campaigns.sort(key=lambda c: float(c.get('availableBudgetRaw') or 0), reverse=True)
    elif args.newest:
        campaigns.sort(key=lambda c: int(c.get('launchedAtMs') or 0), reverse=True)

    print(f"{'#':<3} {'BRAND':<18} {'PAYOUT/CPM':<14} {'REMAINING BUDGET':<18} {'LAUNCHED':<12} {'TITLE':<32}")
    print("=" * 102)

    for i, c in enumerate(campaigns[:args.limit]):
        rate = format_rate(c)
        budget = f"${c.get('availableBudgetRaw', 0):,.2f}"
        brand = str(c.get('brand', 'Unknown'))[:17]
        title = str(c.get('title', 'No Title'))[:30]
        launched = format_date(c.get('launchedAtMs'))[:10]
        print(f"{i+1:<3} {brand:<18} {rate:<14} {budget:<18} {launched:<12} {title:<32}")

    if args.save_brief:
        target = None
        if args.save_brief.isdigit():
            idx = int(args.save_brief) - 1
            if 0 <= idx < len(campaigns):
                target = campaigns[idx]
        else:
            for c in campaigns:
                if args.save_brief in c.get('id', ''):
                    target = c
                    break
        
        if target:
            path = save_campaign_brief(target)
            print(f"\n[+] Saved full campaign brief to: {path}")
        else:
            print(f"\n[-] Could not find campaign matching '{args.save_brief}'")

if __name__ == "__main__":
    main()
