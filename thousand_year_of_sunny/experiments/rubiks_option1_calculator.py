"""
rubiks_option1_calculator.py
Strict Option 1 (Forward Chronological Flow) Rubik's Cube Engine for Episode 1015.
Ensures zero timeline collapse by enforcing:
   start_sec(Tile_1) < start_sec(Tile_2) < ... < start_sec(Tile_n)
Targets 60s - 90s Full Cinematic Video Edits.
"""

import itertools
import json
from dataclasses import dataclass, field
from typing import List, Dict, Tuple

@dataclass
class CandidateTile:
    tile_id: str
    role: str  # 'HOOK', 'BUILD', 'CLIMAX', 'OUTRO'
    name: str
    start_sec: float
    end_sec: float
    duration_sec: float
    color_theme: str  # Emotional frequency: 'PROPHECY', 'AURA', 'TRAGEDY', 'COMBAT'
    vocal_anchor: str
    description: str

def get_candidate_tiles_1015() -> Dict[str, List[CandidateTile]]:
    """
    Harvest candidate tiles from Episode 1015 based on verified Whisper timestamps and scene cuts.
    """
    hooks = [
        CandidateTile(
            tile_id="H1_ACE_DREAM",
            role="HOOK",
            name="Ace Reveals Luffy's Secret Dream",
            start_sec=467.6,
            end_sec=475.0,
            duration_sec=7.4,
            color_theme="PROPHECY",
            vocal_anchor="I won't let anyone else laugh because I believe in him!",
            description="Ace by campfire smiling, telling Yamato about Luffy's impossible dream."
        ),
        CandidateTile(
            tile_id="H2_ODEN_PROPHECY",
            role="HOOK",
            name="Oden's 20-Year Dawn Prophecy",
            start_sec=787.1,
            end_sec=801.0,
            duration_sec=13.9,
            color_theme="PROPHECY",
            vocal_anchor="In twenty years, powerful pirates of the new generation will lead the dawn!",
            description="Yamato crying reading Oden's journal, foretelling the arrival of Luffy."
        ),
        CandidateTile(
            tile_id="H3_SUPERNOVAS_STANDOFF",
            role="HOOK",
            name="Supernovas Standoff on Skull Dome",
            start_sec=985.4,
            end_sec=1003.0,
            duration_sec=17.6,
            color_theme="COMBAT",
            vocal_anchor="Are all you straw hats so fast?!",
            description="5 Supernovas assemble on the roof facing two Emperors of the Sea."
        ),
        CandidateTile(
            tile_id="H4_KAIDO_DARE",
            role="HOOK",
            name="Kaido & Big Mom's Rooftop Challenge",
            start_sec=1135.2,
            end_sec=1144.0,
            duration_sec=8.8,
            color_theme="AURA",
            vocal_anchor="Come on kid! Say it to our faces!",
            description="Kaido and Big Mom towering over rooftop demanding Luffy declare his ambition."
        ),
        CandidateTile(
            tile_id="H5_KINEMON_TRAGEDY",
            role="HOOK",
            name="Kin'emon Bloody & Broken",
            start_sec=1189.5,
            end_sec=1203.0,
            duration_sec=13.5,
            color_theme="TRAGEDY",
            vocal_anchor="I am full of regret... How can I face Lord Oden?!",
            description="Kin'emon crying tears of blood after the Akazaya Nine were brutally defeated."
        ),
    ]

    buildups = [
        CandidateTile(
            tile_id="B1_YAMATO_WAITING",
            role="BUILD",
            name="Yamato Shouting to the Dawn",
            start_sec=816.1,
            end_sec=828.0,
            duration_sec=11.9,
            color_theme="PROPHECY",
            vocal_anchor="You hear that?! I am waiting for you, Luffy!",
            description="Yamato shouting into the snow as destiny converges on Onigashima."
        ),
        CandidateTile(
            tile_id="B2_SUPERNOVAS_DRAW_STEEL",
            role="BUILD",
            name="Worst Generation Standoff Tension",
            start_sec=1045.0,
            end_sec=1065.0,
            duration_sec=20.0,
            color_theme="COMBAT",
            vocal_anchor="Instrumental battle tension / weapon draw soundscapes",
            description="Zoro, Law, Kid, and Killer preparing for war against two Yonko."
        ),
        CandidateTile(
            tile_id="B3_KAIDO_BIGMOM_PROVOCATION",
            role="BUILD",
            name="Yonko Mockery & Rooftop Tension",
            start_sec=1135.2,
            end_sec=1152.0,
            duration_sec=16.8,
            color_theme="AURA",
            vocal_anchor="Kaido & Big Mom taunting the brats",
            description="Emperors looking down with contempt as Luffy enters the arena."
        ),
        CandidateTile(
            tile_id="B4_COLD_WALK_DISRESPECT",
            role="BUILD",
            name="The Cold Walk (Total Silence / Disrespect)",
            start_sec=1155.0,
            end_sec=1185.0,
            duration_sec=30.0,
            color_theme="AURA",
            vocal_anchor="Total Silence + Sandals on Stone Foley. Kaido: 'You ignoring me?!'",
            description="Luffy silently walks between Kaido and Big Mom as if they are invisible NPCs."
        ),
        CandidateTile(
            tile_id="B5_KINEMON_PLEA_PROMISE",
            role="BUILD",
            name="Kin'emon's Plea & Luffy's Wrathful Vow",
            start_sec=1204.0,
            end_sec=1226.0,
            duration_sec=22.0,
            color_theme="TRAGEDY",
            vocal_anchor="Luffy: 'Don't be stupid! Of course I will, because you are my friend!'",
            description="Kin'emon grips Luffy's coat begging him to save Wano; Luffy promises with burning Conqueror's eyes."
        ),
    ]

    climaxes = [
        CandidateTile(
            tile_id="P1_RED_ROC_SAKUGA_SHORT",
            role="CLIMAX",
            name="Red Roc 360° Impact (Compact)",
            start_sec=1354.0,
            end_sec=1365.0,
            duration_sec=11.0,
            color_theme="COMBAT",
            vocal_anchor="Gomu Gomu no... RED ROC! (Explosive Sub-bass Beat Drop)",
            description="360 rotational camera around Gear 3 flame fist slamming Kaido into the skull dome floor."
        ),
        CandidateTile(
            tile_id="P2_RED_ROC_SAKUGA_EXTENDED",
            role="CLIMAX",
            name="Red Roc Full Build & Impact (Extended)",
            start_sec=1345.0,
            end_sec=1365.0,
            duration_sec=20.0,
            color_theme="COMBAT",
            vocal_anchor="Ace flame ghost overlay -> Gear 3 windup -> RED ROC impact explosion",
            description="Complete Ishitani sakuga sequence: Ace's flame merging into Luffy's fist followed by devastating strike."
        ),
    ]

    outros = [
        CandidateTile(
            tile_id="O1_KING_PIRATES_DECLARATION",
            role="OUTRO",
            name="The Pirate King Declaration",
            start_sec=1365.0,
            end_sec=1379.0,
            duration_sec=14.0,
            color_theme="AURA",
            vocal_anchor="I am Monkey D. Luffy! The man who will surpass you both and become King of the Pirates!",
            description="Kaido buried in crater; Luffy stands tall adjusting his straw hat against the stormy sky."
        ),
        CandidateTile(
            tile_id="O2_EMBERS_SILENCE",
            role="OUTRO",
            name="Embers & Straw Hat Silhouette",
            start_sec=1378.0,
            end_sec=1386.0,
            duration_sec=8.0,
            color_theme="PROPHECY",
            vocal_anchor="Atmospheric wind, crackling fire embers, dramatic beat tail",
            description="Slow cinematic pan up to the stormy skies of Onigashima as the new era begins."
        ),
    ]

    return {
        "hooks": hooks,
        "buildups": buildups,
        "climaxes": climaxes,
        "outros": outros
    }

def calculate_rubiks_combinations(target_min_sec=60.0, target_max_sec=90.0):
    pools = get_candidate_tiles_1015()
    hooks = pools["hooks"]
    buildups = pools["buildups"]
    climaxes = pools["climaxes"]
    outros = pools["outros"]

    valid_recipes = []

    # Permute: 1 Hook + 1 or 2 Buildups + 1 Climax + 1 Outro
    # Test single buildup
    for h in hooks:
        for b in buildups:
            for p in climaxes:
                for o in outros:
                    # STRICT OPTION 1: Chronological Order Check
                    # h.start < b.start < p.start < o.start AND no overlap
                    if (h.end_sec <= b.start_sec and 
                        b.end_sec <= p.start_sec and 
                        p.end_sec <= o.start_sec):
                        
                        total_dur = h.duration_sec + b.duration_sec + p.duration_sec + o.duration_sec
                        if target_min_sec <= total_dur <= target_max_sec:
                            valid_recipes.append({
                                "type": "4_STAGE",
                                "tiles": [h, b, p, o],
                                "total_duration": total_dur,
                            })

    # Test two sequential buildups: H -> B1 -> B2 -> P -> O
    for h in hooks:
        for b1 in buildups:
            for b2 in buildups:
                if b1.tile_id == b2.tile_id:
                    continue
                for p in climaxes:
                    for o in outros:
                        # STRICT OPTION 1: Forward Chronological Flow
                        if (h.end_sec <= b1.start_sec and 
                            b1.end_sec <= b2.start_sec and 
                            b2.end_sec <= p.start_sec and 
                            p.end_sec <= o.start_sec):
                            
                            total_dur = (h.duration_sec + b1.duration_sec + 
                                         b2.duration_sec + p.duration_sec + o.duration_sec)
                            if target_min_sec <= total_dur <= target_max_sec:
                                valid_recipes.append({
                                    "type": "5_STAGE",
                                    "tiles": [h, b1, b2, p, o],
                                    "total_duration": total_dur,
                                })

    # Score each recipe for Rubik's Color Harmony & Narrative Catharsis
    scored_recipes = []
    for r in valid_recipes:
        tiles = r["tiles"]
        h, p, o = tiles[0], tiles[-2], tiles[-1]
        build_tiles = tiles[1:-2]
        
        # Color harmony logic
        themes = [t.color_theme for t in tiles]
        score = 0.0
        theme_title = ""
        
        # Scenario 1: The Inherited Destiny Cut (Prophecy dominant)
        if h.color_theme == "PROPHECY" and any(b.color_theme == "PROPHECY" for b in build_tiles):
            score += 45.0
            theme_title = "Inherited Will & 20-Year Destiny"
            # Bonus if Kin'emon vow is included as bridge
            if any(b.color_theme == "TRAGEDY" for b in build_tiles):
                score += 35.0
        
        # Scenario 2: The Cold Walk & Supreme Aura Cut (Aura dominant)
        elif h.color_theme == "AURA" or any(b.tile_id == "B4_COLD_WALK_DISRESPECT" for b in build_tiles):
            score += 40.0
            theme_title = "The Cold Walk & Ultimate Disrespect"
            if any(b.tile_id == "B4_COLD_WALK_DISRESPECT" for b in build_tiles):
                score += 40.0
            if o.tile_id == "O1_KING_PIRATES_DECLARATION":
                score += 15.0

        # Scenario 3: Blood, Tears & Vengeance Cut (Tragedy dominant)
        elif h.color_theme == "TRAGEDY" or any(b.color_theme == "TRAGEDY" for b in build_tiles):
            score += 35.0
            theme_title = "Kin'emon's Tears to Red Roc Catharsis"
            if p.tile_id == "P2_RED_ROC_SAKUGA_EXTENDED":
                score += 30.0
            if o.tile_id == "O1_KING_PIRATES_DECLARATION":
                score += 20.0

        # Scenario 4: The 5 Supernovas Rooftop Clash (Combat dominant)
        elif h.color_theme == "COMBAT":
            score += 30.0
            theme_title = "Worst Generation Rooftop War"
            if any(b.color_theme == "COMBAT" for b in build_tiles):
                score += 30.0

        # Sweet spot duration bonus (around 70s - 80s)
        dur = r["total_duration"]
        if 70.0 <= dur <= 82.0:
            score += 15.0
        elif 65.0 <= dur <= 85.0:
            score += 10.0

        r["score"] = score
        r["theme_title"] = theme_title
        scored_recipes.append(r)

    # Sort descending by score
    scored_recipes.sort(key=lambda x: x["score"], reverse=True)
    return scored_recipes

def main():
    print("=" * 80)
    print("🎲 RUBIK'S CUBE COMBINATORIAL SOLVER (STRICT OPTION 1: FORWARD CHRONOLOGY)")
    print("   Enforces: start_sec(H) < start_sec(B) < start_sec(P) < start_sec(O)")
    print("   Target Range: 60s - 90s Full Cinematic Video")
    print("=" * 80)

    pools = get_candidate_tiles_1015()
    print(f"\n[STAGE 1: CANDIDATE POOLS MINED]")
    print(f"  • Hooks (H):    {len(pools['hooks'])} discovered")
    for h in pools['hooks']:
        print(f"    - [{h.tile_id}] ({h.start_sec:.1f}s - {h.end_sec:.1f}s | {h.duration_sec:.1f}s): {h.name} [{h.color_theme}]")
    
    print(f"\n  • Buildups (B): {len(pools['buildups'])} discovered")
    for b in pools['buildups']:
        print(f"    - [{b.tile_id}] ({b.start_sec:.1f}s - {b.end_sec:.1f}s | {b.duration_sec:.1f}s): {b.name} [{b.color_theme}]")

    print(f"\n  • Climaxes (P): {len(pools['climaxes'])} discovered")
    for p in pools['climaxes']:
        print(f"    - [{p.tile_id}] ({p.start_sec:.1f}s - {p.end_sec:.1f}s | {p.duration_sec:.1f}s): {p.name} [{p.color_theme}]")

    print(f"\n  • Outros (O):   {len(pools['outros'])} discovered")
    for o in pools['outros']:
        print(f"    - [{o.tile_id}] ({o.start_sec:.1f}s - {o.end_sec:.1f}s | {o.duration_sec:.1f}s): {o.name} [{o.color_theme}]")

    # Run Combinatorial Calculation
    recipes = calculate_rubiks_combinations(target_min_sec=60.0, target_max_sec=90.0)
    print(f"\n[STAGE 2: RUBIK'S COMBINATORIAL CALCULATION RESULT]")
    print(f"  • Total Valid Non-Collapsing 60s-90s Combinations Found: {len(recipes)}")

    # Group by distinct thematic faces (Rubik's distinct color sides)
    seen_themes = set()
    distinct_top_recipes = []
    for r in recipes:
        if r["theme_title"] not in seen_themes:
            seen_themes.add(r["theme_title"])
            distinct_top_recipes.append(r)

    print(f"  • Distinct Color Faces (Yield N): {len(distinct_top_recipes)} Top-Tier Video Recipes\n")
    print("=" * 80)

    for idx, r in enumerate(distinct_top_recipes, 1):
        print(f"\n🏆 VIDEO RECIPE #{idx}: {r['theme_title'].upper()}")
        print(f"   Total Duration: {r['total_duration']:.1f} seconds | Score: {r['score']:.1f}")
        print(f"   Chronological Timeline Check: PASSED (Forward Flow Only, Zero Collapses)")
        print(f"   -------------------------------------------------------------------------")
        for step_idx, tile in enumerate(r['tiles'], 1):
            print(f"   [{step_idx}] {tile.role:<6} | {tile.start_sec:6.1f}s -> {tile.end_sec:6.1f}s ({tile.duration_sec:4.1f}s) | [{tile.color_theme:<8}] {tile.name}")
            print(f"       Vocal/SFX: \"{tile.vocal_anchor}\"")
        print(f"   -------------------------------------------------------------------------")

if __name__ == "__main__":
    main()

