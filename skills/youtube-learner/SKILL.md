---
name: youtube-learner
description: Learn topics comprehensively from YouTube video transcripts using yt-dlp
allowed-tools: execute,read_file,write_file,clean_transcript
---

# YouTube Learner Skill

## Purpose
Create comprehensive learning reports by researching YouTube videos on any topic.
This is the PRIMARY skill for the ralph-youtube-learner project.

## Workspace Structure

This skill creates the following files in workspace/:

| File/Folder | Purpose |
|-------------|---------|
| `report.md` | Main output - the learning report |
| `transcripts/` | Folder for downloaded video transcripts (.vtt and .txt) |
| `evaluation.json` | Your self-evaluation scores (REQUIRED) |
| `query_history.json` | Track YouTube searches to avoid duplicates |

**Create the transcripts/ folder** when you first download a transcript:
```bash
# The folder is created automatically by yt-dlp output path
execute('yt-dlp --write-auto-sub ... -o "transcripts/{video_id}" ...')
```

Do NOT create files from other skills (no game.html, no README.md for games, etc.)

## Shell Commands (use via execute())

### Search YouTube
Find videos matching a search query:
```bash
yt-dlp "ytsearch10:{query}" --print "%(id)s|%(title)s|%(duration_string)s|%(view_count)s" --no-download
```
- Replace `{query}` with your search terms
- Change `10` to adjust result count (e.g., `ytsearch5:`)
- Output format: `video_id|title|duration|view_count`

**Example:**
```bash
execute('yt-dlp "ytsearch5:vector database explained" --print "%(id)s|%(title)s|%(duration_string)s|%(view_count)s" --no-download')
```

### Download Transcript
Download subtitles for a video:
```bash
yt-dlp --write-auto-sub --sub-lang en --skip-download -o "transcripts/{video_id}" "https://www.youtube.com/watch?v={video_id}"
```
- Replace `{video_id}` with the YouTube video ID
- Downloads to workspace/transcripts/ folder
- Creates .vtt file (needs cleaning)

**Example:**
```bash
execute('yt-dlp --write-auto-sub --sub-lang en --skip-download -o "transcripts/dQw4w9WgXcQ" "https://www.youtube.com/watch?v=dQw4w9WgXcQ"')
```

### Clean Transcript
After downloading, convert VTT to clean text:
```python
clean_transcript("{video_id}")  # Use the tool, not execute()
```
This removes timestamps and formatting, saves to `transcripts/{video_id}.txt`

## Complete Workflow

### Step 1: Search for Videos
```python
# Search YouTube for topic
result = execute('yt-dlp "ytsearch5:{topic} explained" --print "%(id)s|%(title)s|%(duration_string)s|%(view_count)s" --no-download')
# Parse results to get video IDs
```

### Step 2: Download Best Transcripts
```python
# For each promising video ID:
execute('yt-dlp --write-auto-sub --sub-lang en --skip-download -o "transcripts/{video_id}" "https://www.youtube.com/watch?v={video_id}"')
clean_transcript("{video_id}")
```

### Step 3: Read and Synthesize
```python
# Read cleaned transcripts
content = read_file("workspace/transcripts/{video_id}.txt")
# Extract insights and update report
```

### Step 4: Update Report
Write synthesized knowledge to workspace/report.md covering:
- WHAT: Definitions, components, structure
- WHY: Motivation, problems solved, benefits
- HOW: Mechanisms, processes, algorithms
- WHEN: Timeline, evolution, milestones
- WHO: Key people, organizations
- WHERE: Applications, use cases

## Search Query Strategies

| Knowledge Gap | Query Pattern |
|---------------|---------------|
| Definitions | "{topic} explained simply" |
| Mechanisms | "how {topic} works" |
| History | "{topic} history evolution" |
| Comparisons | "{topic} vs {alternative}" |
| Applications | "{topic} real world examples" |
| Deep dive | "{topic} tutorial advanced" |

## Video Selection Criteria

Prioritize videos with:
1. **High view count** - Community validated content
2. **10-30 min duration** - Detailed but focused
3. **Recent upload** - Current information
4. **Relevant title** - Matches your specific need

## Output Format

After each iteration, produce:
1. Updated `workspace/report.md` with new knowledge
2. Track sources at bottom of report:
   ```markdown
   ---
   *Sources: YouTube - {video_id} ({title})*
   ```

## Quality Guidelines

- Avoid duplicate searches (check query_history.json)
- Cross-reference facts across multiple videos
- Note speaker credentials if mentioned
- Flag uncertain or conflicting information
- Update knowledge_map.json after synthesizing

---

## Self-Evaluation (REQUIRED Each Iteration)

**CRITICAL**: You MUST self-evaluate at the end of EVERY iteration.
This is the RALPH pattern - you are the judge, not external code.

### Step 5: Evaluate Your Work

After updating report.md, you MUST:

1. **Score each dimension** (0-100) using the criteria below
2. **Calculate weighted total**: `score = WHAT*0.25 + WHY*0.15 + HOW*0.30 + WHEN*0.10 + WHO*0.05 + WHERE*0.15`
3. **Add quality bonuses** (max +30 total)
4. **Identify blind spots** - which dimensions need more work?
5. **Write evaluation to workspace/evaluation.json**:
   ```json
   {
     "iteration": 1,
     "score": 72,
     "dimensions": {
       "what": 85,
       "why": 70,
       "how": 65,
       "when": 50,
       "who": 40,
       "where": 75
     },
     "quality_bonuses": {
       "ascii_diagrams": 5,
       "source_citations": 5,
       "clear_structure": 5
     },
     "blind_spots": ["WHEN needs timeline", "WHO needs key people"],
     "next_action": "Search for history and key researchers"
   }
   ```

### Step 6: Decide Completion

Based on your self-evaluation:
- **If score >= 70**: Output `DONE: Report complete with score X/100. [brief summary]`
- **If score < 70**: Output `CONTINUE: Need more [dimension]. Score: X/100`

---

## Evaluation Criteria

### Knowledge Dimensions

| Dimension | Weight | What to Check |
|-----------|--------|---------------|
| **WHAT** | 25% | Clear definition, components, structure, terminology |
| **WHY** | 15% | Motivation, problems solved, benefits, importance |
| **HOW** | 30% | Step-by-step process, mechanisms, algorithms |
| **WHEN** | 10% | Timeline, history, evolution, milestones |
| **WHO** | 5% | Key people, organizations, contributors |
| **WHERE** | 15% | Applications, use cases, real-world examples |

### Scoring Rubric

For each dimension:
- **80-100**: Dedicated section with thorough, detailed coverage
- **50-79**: Mentioned but incomplete or shallow
- **0-49**: Missing, superficial, or barely touched

### Quality Bonuses

Add to your weighted score (max +30 total):
- **ASCII diagrams** (+5-15): Visual explanations of concepts
- **Source citations** (+5): YouTube video references at bottom
- **Clear structure** (+5): Well-organized headings and flow
- **Misconceptions addressed** (+5): Common mistakes explained

### Completion Threshold

- **Minimum**: 70/100 overall score to say DONE
- **Target**: 80/100 for high-quality reports

---

## Example Session

**Topic**: "transformer architecture basics"

**Iteration 1**:
1. Search: `yt-dlp "ytsearch5:transformer architecture explained" ...`
2. Found: `abc123|Transformers Explained|15:32|500000`
3. Download: `yt-dlp --write-auto-sub ... "https://youtube.com/watch?v=abc123"`
4. Clean: `clean_transcript("abc123")`
5. Read: `read_file("workspace/transcripts/abc123.txt")`
6. Synthesize into report.md covering WHAT and HOW dimensions
7. Update knowledge_map.json

**Continue until**: Quality score >= 70 or max iterations reached
