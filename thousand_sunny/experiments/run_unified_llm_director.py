"""
run_unified_llm_director.py - Unified LLM Multimodal Director
Combines ALL 4 DATASETS:
1. Macro Episode Synopsis (Megumi Ishitani direction, Oden prophecy, Rooftop climax)
2. Online Community Pulse (Reddit r/OnePiece & r/anime top reactions, emotional tears, viral moments)
3. Local Whisper Telemetry (Verified dialogue boundaries and exact scene timestamps)
4. Music Candidate Library & Audio Directorial Engine (Track options, peak drop markers, emotional profiles)

Goal: Have Gemini 3.5 Flash design BOTH the visual cuts AND the dynamic audio/song architecture
to guarantee emotional resonance and frame-perfect beat-to-impact alignment.
"""

import os
import sys
sys.path.insert(0, ".")
import json
from pathlib import Path
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding='utf-8')
load_dotenv(override=True)

import google.genai as genai

def main():
    api_key = os.getenv("GEMINI_API_KEY")
    model_name = os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash")
    if not api_key:
        print("ERROR: GEMINI_API_KEY not found in .env")
        return

    print("=" * 80)
    print("🧠 PREPARING UNIFIED MULTIMODAL DIRECTORIAL PAYLOAD FOR GEMINI")
    print(f"   Model: {model_name}")
    print("   Datasets: Macro Synopsis + Reddit Pulse + Whisper Telemetry + Music Library")
    print("   Output: 60s - 90s Full Cinematic Video + Emotionally Synced Soundtrack Blueprint")
    print("=" * 80)

    # -------------------------------------------------------------------------
    # DATASET 1: MACRO EPISODE PLOT SUMMARY & CULTURAL SIGNIFICANCE
    # -------------------------------------------------------------------------
    dataset_1_synopsis = """
Title: One Piece Episode 1015 - "Straw Hat Luffy! The Man Who Will Become the King of the Pirates!"
Director: Megumi Ishitani (Universally recognized as a modern anime masterpiece)
Narrative Essence:
- Deep emotional inheritance connecting Gol D. Roger, Kozuki Oden, Portgas D. Ace, and Monkey D. Luffy.
- Wano Country's 20 years of unbearable suffering and starvation under Kaido's tyrannical rule.
- Kin'emon and the Akazaya Nine are completely broken, bleeding out, crying tears of blood, humiliated that they couldn't avenge Lord Oden.
- Luffy arrives on the roof of Skull Dome. Kaido roars at him, demanding to know his ambition.
- The Cold Walk: Luffy ignores two giant Emperors of the Sea (Kaido and Big Mom) like invisible background NPCs, walking past them in slow motion with his hands in his pockets to reach his dying friend Kin'emon.
- Kin'emon grips Luffy's coat with bloody hands: "Will you deliver this country? Can you carry the weight for me?"
- Luffy comforts Kin'emon gently, then rises with burning Conqueror's Haki eyes: "Don't be stupid. Of course I will. Because you are my friend!"
- Climax: Gear 3 flame merges with Ace's spirit into the Gomu Gomu no Red Roc, executed with a 360-degree rotational camera that drives Kaido's head directly into the skull floor.
- Outro: Luffy stands tall amidst smoke and crackling embers: "I am Monkey D. Luffy, the man who will surpass you both... And I'm gonna be King of the Pirates!"
"""

    # -------------------------------------------------------------------------
    # DATASET 2: ONLINE COMMUNITY DISCUSSIONS & FAN PULSE
    # -------------------------------------------------------------------------
    dataset_2_online_sentiment = """
[SOURCE: Reddit r/OnePiece & r/anime Episode 1015 Top Upvoted Threads]
- "Megumi Ishitani didn't just animate an episode; she captured 25 years of human soul. Kin'emon crying blood broke me into pieces."
- "The disrespect of Luffy walking past Kaido and Big Mom in silence is cold, but what makes it transcendent is that he is walking to comfort his dying friend. It's not just aura—it's heart."
- "DO NOT put aggressive gym phonk on Kin'emon crying! It completely ruins the emotional weight. This scene demands cinematic beauty, sweeping piano, and an orchestral explosion on the Red Roc punch!"
- "The Red Roc punch needs the music to breathe: tension in the walk, heartbreak in the vow, a split-second silence vacuum right before the hit, and then an absolute orchestral/percussive drop on the punch!"
- Community Consensus:
  * Emotional Tone: Nostalgic Tears -> Cold Tense Aura -> Tragic Heartbreak -> Fierce Wrath -> Glorious Catharsis.
  * Viral Climax Anchor: The Red Roc impact frame is the single biggest moment in Wano act 3.
"""

    # -------------------------------------------------------------------------
    # DATASET 3: MICRO TELEMETRY & VERIFIED TIMESTAMPS
    # -------------------------------------------------------------------------
    dataset_3_telemetry = """
[VERIFIED EPISODE CLOCK TIMESTAMPS & NATURAL SCENE CUTS]
1. Kaido's Dare:
   [1135.00s - 1143.90s] (8.90s)
   Kaido: "Come on, kid! Where's that bravado of yours? Tell us what you're gonna be. I dare you. Say it to our faces!"
   (Natural scene boundary at 1143.90s right before Luffy walks).

2. The Cold Walk (Silent Disrespect):
   [1144.00s - 1152.50s] (8.50s)
   Visual: Luffy walking silently in slow motion right between Kaido and Big Mom. Focus on straw hat, red ribbon, sandals on stone.

3. Kin'emon's Breakdown & Luffy's Oath:
   [1206.20s - 1223.80s] (17.60s)
   Kin'emon: "Can you carry the weight for me? Will you deliver this country?"
   Luffy: "Don't be stupid. Of course I will. Because you are my friend!"
   (Visual: Tears of blood on Kin'emon's face -> Luffy's Conqueror's eyes flare red).

4. Kaido's Interruption Roar:
   [1228.80s - 1231.40s] (2.60s)
   Kaido: "You ignoring me?!"

5. The Red Roc Sakuga Strike:
   [1332.50s - 1345.00s] (12.50s)
   [1332.50s - 1338.00s]: Luffy leaps into the air: "Gomu Gomu no..."
   [1338.00s - 1345.00s]: Gear 3 flame -> 360-degree rotational camera -> RED ROC impact on Kaido's face!
   (CRITICAL IMPACT FRAME: exactly at 1338.00s in source episode / punch connects).

6. Crater Aftermath:
   [1360.00s - 1364.00s] (4.00s)
   Visual: Kaido crushed into the roof crater, smoke rising, Big Mom stunned.

7. The Pirate King Historic Declaration:
   [1364.00s - 1373.00s] (9.00s) Luffy: "I am Monkey D. Luffy, the man who will surpass you..."
   [1375.50s - 1381.00s] (5.50s) Luffy: "And I'm gonna be KING OF THE PIRATES!"
"""

    # -------------------------------------------------------------------------
    # DATASET 4: CANDIDATE MUSIC TRACKS & AUDIO PROFILES
    # -------------------------------------------------------------------------
    dataset_4_music_library = """
[AVAILABLE SOUNDTRACKS IN OUR AUDIO ENGINE]
Track A: "Experience" - Ludovico Einaudi (Cinematic Orchestral / Emotional Crescendo)
- Duration: 315 seconds (Full unclipped master)
- Musical Profile:
  * 0:00 - 1:15: Melancholic, minimalist solo piano. Intimate, cold, and emotional.
  * 1:15 - 1:55: Sweeping, emotional orchestral strings enter, building profound sadness and hope.
  * 1:55 - 2:00: Strings accelerate into an intense cinematic riser.
  * 2:00.80 (120.80s): THE LEGENDARY CRESCENDO DROP. Massive orchestral percussion, heavy drums, and soaring strings detonate in pure emotional ecstasy.
- Pros: Perfectly matches Kin'emon's tragedy, the Cold Walk tension, and gives chills on the punch.

Track B: "METAMORPHOSIS" - INTERWORLD (Dark Phonk)
- Duration: 142.8 seconds
- Musical Profile: High-tempo (130 BPM), distorted 808s, aggressive cowbells, repetitive dark drift beat.
- Drop: 11.0s and 73.4s.
- Pros: Popular for short gym/sigma edits.
- Cons: High dissonance with crying characters; cowbells sound inappropriate over Kin'emon weeping blood.

Track C: "Montagem - PR Funk" - S3BZS (Brazilian Phonk)
- Duration: 95 seconds
- Musical Profile: Raw aggressive baile funk bass, vocal chants. Drop at 8.2s.
- Cons: Completely incompatible with tragic emotional storytelling.

Track D: "One Piece Epic Red Roc Suite" - Samuel Kim (Anime Symphonic Hybrid)
- Duration: 240 seconds
- Musical Profile: Orchestral arrangement of Oden's theme blending into modern epic battle choir. Drop at 85.0s.
"""

    # -------------------------------------------------------------------------
    # SYSTEM PROMPT FOR GEMINI 3.5 FLASH
    # -------------------------------------------------------------------------
    system_instruction = """You are the Lead Creative Director and Multimodal Audio-Visual Architect for Thousand Sunny.
Your job is to analyze the complete editorial package (Plot Synopsis, Fan Sentiment, Whisper Telemetry, and Candidate Soundtracks) to design a cohesive, emotionally resonant 60s - 85s Masterpiece Video Edit for One Piece Episode 1015.

You must:
1. AUDIO-VISUAL HARMONY ANALYSIS:
   - Critique why certain music genres (e.g. Phonk) fail when paired with emotional scenes like Kin'emon crying blood.
   - Select the optimal track from Dataset 4 that honors the narrative arc (Tension -> Tears -> Sacred Oath -> God-tier Sakuga -> Historic Declaration).
2. MATHEMATICAL BEAT-TO-IMPACT SYNCHRONIZATION:
   - Identify the exact video timestamp of the Red Roc punch impact (T_impact_video).
   - Identify the exact track timestamp of the chosen song's primary crescendo/drop (T_drop_song).
   - Calculate the precise Song Start Offset:
     Song_Start_Sec = T_drop_song - T_impact_video
   - Ensure the song builds naturally from quiet piano during the walk, swells during the tears, hits a 0.3s vacuum, and detonates the drop right on the punch.
3. OUTPUT A STRICT, MACHINE-READABLE JSON MANIFEST that specifies both the visual cuts and the dynamic audio automation envelope."""

    prompt = f"""=== DATASET 1: MACRO EPISODE SYNOPSIS ===
{dataset_1_synopsis}

=== DATASET 2: ONLINE COMMUNITY DISCUSSIONS & SENTIMENT ===
{dataset_2_online_sentiment}

=== DATASET 3: MICRO TELEMETRY & VERIFIED TIMESTAMPS ===
{dataset_3_telemetry}

=== DATASET 4: SOUNDTRACK CANDIDATES & PROFILES ===
{dataset_4_music_library}

=== DIRECTORIAL MISSION ===
1. Analyze the candidate tracks: Why did phonk feel out of place earlier? Which track from Dataset 4 is the definitive artistic choice for this scene, and why?
2. Design the complete timeline (60s - 80s) moving strictly chronologically (Option 1 forward flow).
3. Compute the exact mathematical alignment for the chosen soundtrack:
   - What is T_impact_video?
   - What is T_drop_song?
   - What is the exact Song Start Offset?
4. Detail the dynamic audio behavior:
   - Where is the piano?
   - Where does the volume duck or filter during the Cold Walk?
   - Where do strings swell for Kin'emon?
   - Where is the 0.3s silence vacuum?
   - How does the drop land on Red Roc?
5. Provide your full directorial analysis followed by the JSON Edit Manifest."""

    print("\n[PROMPT READY] Sending unified multimodal payload to Gemini 3.5 Flash...")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=genai.types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.3,
        )
    )

    print("\n" + "=" * 80)
    print("🤖 EXACT RAW DIRECTORIAL RESPONSE FROM GEMINI 3.5 FLASH:")
    print("=" * 80 + "\n")
    print(response.text)
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()

