# PADUA • The shared shelf

Build an annual, interactive report from the PABC's favorite books. Open `output/ReadingClub.html` locally in a browser. The analysis works offline and the cover images stay separate. The finished HTML contains the readers’ names, IDs and selections. Treat it as private.

## Next year’s checklist

1. Archive the previous year’s `data/`, `output/` and working code together. The build overwrites files in the output directory.
2. Prepare the new year’s CSVs in `data/`. Check the reader mapping, grouped covers and catalog matches.
3. Set the year explicitly, build the report and run the checks below.
4. Review the generated HTML locally. Confirm the year, names, counting rules and network behavior.
5. Deploy the annual report, test the new invitation in a private window and share the full link.

The examples use **2027**. Change the year in the build and both deployment paths together. Passing a year to Python changes the report label. It does not select a different input folder.

## Prepare the inputs

Keep the CSV headers exactly as shown. Save as UTF-8 and preserve accents. When importing into a spreadsheet, treat `User ID` as text so `01` stays `01`.

| File | Columns | Purpose |
|---|---|---|
| `data/books.csv` | `User ID,Title,Author` | Original extraction, read by reconciliation. Keep the raw values for comparison. |
| `data/verified.csv` | `User ID,Slot,Title,Author,Group,Source` | Reviewed selections used for analysis. One row per visible cover. |
| `data/mapping.csv` | `username,ID` | One row per reader. Integer `ID` 1 corresponds to `User ID` 01. Check for missing or duplicate IDs. |
| `data/catalog.csv` | `title,author,year,genre,reference` | One row per work. Additional metadata columns may follow. |

### Review the covers

The analysis starts from CSVs. Image extraction and visual review happen before the build.

- Compare each shortlist with its image. Correct titles and authors in `verified.csv` and keep the image filename in `Source`.
- Number slots from left to right. Slot position carries no ranking. Leave `Group` empty for a standalone book.
- For a bundle, repeat the same reader ID, slot and nonempty group label on every member row. Enter covers in reading order. Use consistent labels for equivalent bundles. The current grouping key combines the label and author, so review mixed-author bundles separately.
- Keep short lists as submitted. Never add books to reach five.

### Review the catalog

Match each verified title and author to exactly one catalog row. Matching normalizes Unicode, case and whitespace. Punctuation, subtitles and author spelling can still break a match. Use consistent author names across works.

Use the original publication year, including the original-language release for translations. The reference may point to a later edition. Leave an unknown year empty. Assign one broad editorial `genre` per work and keep genre labels consistent across years.

The enhanced catalog adds optional fields. The current scoring uses `genre`. Replacing the CSV alone does not enable multi-label scoring.

| Fields | Interpretation |
|---|---|
| `ai_bisac_codes`, `ai_bisac_headings`, `bisac_reference` | Editorial AI assignments using the published BISAC vocabulary. Codes and headings correspond in order. |
| `lcsh_topics`, `lcgft_terms`, `marc_bisac_headings`, `marc_reference` | Topics, genre/form terms and explicit BISAC headings found in library records, with a record link. Coverage varies. |
| `ai_themes`, `ai_tone`, `ai_style`, `description_reference` | AI interpretations of reading appeal and, where available, a description link. |

Split multivalued fields on the vertical bar (`|`). Preserve existing assignments when reusing works. New books need a separate metadata review. The build does not fetch or regenerate these fields.

## Build and check

Use Python 3.10+ from the project root. The core analysis uses the standard library and local project modules. Keep `component_layout.py`, the username helper and `report.html.in` alongside the working analysis code. The optional `Explore.ipynb` uses Jupyter, IPython and pandas.

Run this in a notebook or Python session from the project root.

```python
from pathlib import Path
import analyze

year = 2027
out = Path("output")
analyze.main(Path("data"), out, year)
```

In the username-enabled version, `main()` calls the following **after** writing the HTML. Keep this call inside the build so every regeneration includes names.

```python
add_usernames(out / "ReadingClub.html", folder / "mapping.csv")
```

Then run the checks from the project root.

```bash
python3 check.py
```

The original checker reads `data/` and `output/` directly and expects `slots`, `covers` and `first`. If you use year-specific folders or remove a mode from Python, update the checker to match. Hiding a dropdown option alone leaves the corresponding Python output intact.

### Where to make changes

| File | Responsibility |
|---|---|
| `analyze.py` | Input matching, grouped metadata, profiles, similarity weights, candidate ranking, exports and HTML generation |
| `report.html.in` | Reusable HTML, CSS and JavaScript, including the reader dropdown, community detection, edge weights and explanatory text |
| `component_layout.py` | Layout of the closest-match trees in builds that include that view |
| `add_usernames()` | Adds names and reader labels to the generated HTML |
| `index.php` | Annual invitation and access control on the server |

Edit the template for lasting UI changes. The build inserts the year's analysis at `__DATA__`. Direct edits to the generated HTML disappear on the next build. Earlier patch scripts were one-time migrations. Keep the updated source files and avoid reapplying patches each year.

### Inspect the output

- `ReadingClub.html` is the only generated report file needed on the server.
- `analysis.json` contains the data used to build the report. Inspect it when checking scores and grouped years.
- `reconciliation.csv` compares extracted and reviewed title/author pairs within each ID, ignoring order. Unmatched columns are independent lists. A difference may be punctuation or spelling.
- `audit.csv` lists individual covers, source filenames and matched metadata. Check for unexpected blanks.
- `<mode>_picks.csv`, `<mode>_pairs.csv` and `<mode>_recommendations.csv` contain selections, all reader pairs and suggestions. Resolve book codes using the picks file from the same mode and build.

## How to read the report

### Counting series

| Report option | Mode | Rule |
|---|---|---|
| Keep series grouped | `slots` | One selection per bundle. A group label and an individual volume are distinct picks. |
| Count every cover | `covers` | Count each individual work. Long series carry more weight and can create additional matches. |

The intended grouped rule uses **one genre and the earliest known publication year among the submitted books**. Leave the year empty if all member years are unknown. Check that the loader implements this before publishing. Earlier builds set the grouped year to blank.

The legacy `first` mode uses the first row in each slot, which may be a later volume in a series. Keep it out of the reader-facing dropdown. All modes retain every reader. The book index and genre and era charts count each distinct pick once. Reader profiles use each reader’s own picks.

### Reader network

Start on **All readers** with no highlighted reader. Select a circle or a name to see a shortlist, connections, closest matches and recommendations. Choose **All readers** again to clear the selection.

- **Same book** connects readers who share a pick.
- **+ Author** adds links for readers who chose different works by the same author.
- **Communities** uses those book and author links. Solid lines indicate shared books. Dashed lines indicate author-only connections. Color and letter identify the group. Positions are approximate. Readers without links appear separately.
- **Closest match**, where retained, draws an arrow to each reader’s highest positive similarity match. Ties resolve by reader ID for the graph. Two arrowheads mean both readers chose each other. Profiles show all ties for the highest positive score.

For communities, use Louvain with **resolution 1.0** and fixed **2:1** weighting. Each shared book contributes two points and each additional shared author contributes one. Authors already represented by a shared title receive no extra credit. A pair sharing two books and one additional author contributes five points but counts as one link. The algorithm determines the number of groups each year.

### Reader similarity

Edit `WEIGHTS` in `analyze.py` to change profile scoring. Community weighting is separate.

| Component | Weight | What overlaps |
|---|---:|---|
| Books | 50% | Distinct shared picks |
| Authors | 20% | Distinct shared authors, excluding authors of shared titles from the numerator |
| Genres | 20% | Counts by editorial genre |
| Publication eras | 10% | Counts by era |

For each component, add the smaller count in each matching category, double that sum and divide by the two readers’ combined counts. Each reader’s full distinct-author count stays in the author denominator. Omit missing metadata from the relevant profile. An empty denominator gives zero.

Eras are before 2000, 2000–09, 2010–19, 2020–24 and each year from 2025 onward. Scores describe the submitted lists only. A short list or a long series can materially affect the result.

### Recommendations

Start with the similarity score of the closest reader who picked the candidate. Add 0.25 for a familiar author, 0.15 times the fraction of the target reader’s picks in that genre and 0.04 for a familiar era.

Exclude group labels and all covers the reader submitted, including covers hidden by grouping. Break ties by title, then book code. Return up to three suggestions from different authors. Members may have read a suggestion outside their shortlist, and later series installments can appear.

## 2026 reference checks

Use these figures to check a rebuild of the original 2026 data. Each new year will have its own totals.

| Measure | 2026 |
|---|---:|
| Readers | 32 |
| Unique reader pairs | 496 |
| Grouped selections | 157 |
| Distinct grouped picks | 118 |
| Individual covers | 170 |
| Distinct individual works | 130 |

Reader 25 submitted two covers. Reader 08 grouped eight Matt Dinniman books. Reader 22 grouped four Ferrante books and four Hobb books. In the cover view, readers 22 and 29 share *The Story of a New Name*.

For the earliest-year rule, expect **2020** for the Dinniman bundle, **2011** for the Ferrante bundle and **1997** for the Hobb bundle. The Hobb submission starts with *Assassin’s Quest*.

Before publishing, check for older code that preselects reader 22 or calls `initialReader(d)`, displays a blank year for every bundle, or offers interactive edge weights. The automated checks do not verify these UI and methodology choices.

## Deploy on Web Hosting Hub

The annual report uses cPanel and a shared PHP invitation link. WordPress runs separately. The supplied PHP file assumes HTTPS on `lstarnes.com` with `public_html` as the document root.

### 1. Create the annual folders

In cPanel → File Manager, start in the account home directory. Create both year folders. The private directory is a **sibling** of `public_html`.

```text
Home Directory/
├── padua-private/
│   ├── 2026/
│   │   ├── ReadingClub.html
│   │   └── invite.txt
│   └── 2027/
│       └── ReadingClub.html
└── public_html/
    └── padua/
        ├── favicon.png
        ├── 2026/
        │   └── index.php
        └── 2027/
            └── index.php
```

### 2. Upload the report and reuse the PHP file

1. Upload the new HTML to `padua-private/2027/ReadingClub.html`. Preserve capitalization.
2. Copy the previous year’s `index.php` to `public_html/padua/2027/index.php`. It reads the year from its folder name.
3. Leave `invite.txt` behind. Each year generates its own key.
4. Check that no report copies, old `index.html`, source CSVs or invitation files remain under `public_html`. Keep cPanel Directory Privacy off for the invitation-based setup.
5. If using a shared favicon, keep `favicon.png` in the public `padua/` folder and reference `../favicon.png` in the template.

### 3. Create and share the invitation

Open [the 2027 entry page](https://lstarnes.com/padua/2027/index.php). With the report in place, the first visit creates `padua-private/2027/invite.txt` if it is missing. Later visits reuse the same key.

Open that file in File Manager and copy the **entire URL**, including `#key=` and everything after it. Use the full URL as the destination behind descriptive link text such as **PADUA 2027 Reading Report**. Avoid third-party shorteners. The clean address shown after sign-in omits the key and will not admit a new visitor.

Anyone with the invitation can open the report and forward it. Keep invitations out of source control, screenshots and public posts. Access requires JavaScript and cookies. The PHP session lasts up to 12 hours and can expire sooner on the host.

### 4. Test before sending

- [ ] In a fresh private window, the bare URL shows invitation instructions.
- [ ] The full invitation opens the report and the key disappears from the address bar.
- [ ] The year, reader names and counts match the local report.
- [ ] All readers opens without a selection. Selecting and clearing a reader works in every network view.
- [ ] Series controls, search, recommendations and community summaries work on desktop and mobile.
- [ ] In a separate browser with no existing session, the bare URL still hides the report after an authorized visit.
- [ ] The previous year’s invitation still opens that year’s report.

### Update or revoke access

**Correct the report.** Rebuild locally and replace only the private `ReadingClub.html`. The existing invitation stays valid.

**Rotate the link.** Delete that year’s private `invite.txt`, visit the bare entry page, then retrieve and test the new invitation. The next request creates a new key even if someone else visits first. Previous links and sessions lose access on subsequent requests. Already downloaded copies remain readable.

**Take a report offline.** Move the private HTML out of its year folder. Deleting only the invitation file triggers key rotation.

### Troubleshooting

| Symptom | Check |
|---|---|
| Browser asks for a username and password | Check cPanel Directory Privacy on the year folder and its parent. |
| Bare URL shows the report | Retest with a fresh browser session. Check for public HTML copies and shared caching. |
| Invitation instructions appear after clicking | Copy the complete link from `invite.txt`. Check JavaScript and cookies. |
| Invalid or expired invitation | Check that the link matches the current year’s invitation file. |
| Installation path error | Confirm the domain root is `public_html` and the public path is `padua/YYYY/index.php`. |
| Private report or invitation error | Check folder location, filename case and PHP read/write permissions in the private year folder. |
| IDs appear without usernames | Check `mapping.csv` and confirm `add_usernames()` ran after the HTML was written. |
| Wrong year or old data | Check the year argument, input folder, output folder and private upload destination. |
