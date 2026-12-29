# PADUA • The shared shelf

Open output/ReadingClub.html in a browser. No network connection is needed. The file contains reader IDs and all their selections. The images are not embedded.

## Reproduce

Python 3.10+ with the standard library is sufficient. Run from this project folder.

    python3 analyze.py
    python3 check.py

Explore.ipynb is optional and uses Jupyter, IPython and pandas. Keep leading zeroes in reader IDs. Edit data/verified.csv or data/catalog.csv and rerun analyze.py, which replaces generated files in output. The standalone bootstrap creates a new folder each time.

## Sources and review

- data/books.csv is the original extraction. It is only used for comparison.
- data/verified.csv contains manual visual transcriptions of the 32 PNGs. Each row is one cover. Slot counts from left to right and carries no ranking. Small covers within a group follow reading order. Use the same nonempty Group and Slot within a bundle. Titles are normalized for punctuation and some subtitles are omitted. This reproducible analysis starts from transcribed data. It does not OCR the images.
- data/catalog.csv gives each work one editorial genre, a working original publication year, and a bibliographic reference. Years target original book releases, including translations in the original language. Linked editions can differ. These are editable judgments, not metadata extracted from covers.
- output/reconciliation.csv compares original and image pairs within each ID ignoring order, case and whitespace. Differences include harmless spelling or punctuation variants. The two columns of unmatched pairs do not indicate one-to-one substitutions. output/audit.csv lists all covers with metadata and filenames.
- Reader 25 shows only two covers. No missing picks were imputed. No sets are identical. Reader 08 has eight Matt Dinniman covers in slot one. Reader 22 has four Ferrante covers and four Hobb covers in the first two slots.

## Counting rules

- slots (default) counts each grouped selection once with its own label, one genre and no publication year. Individual books and group labels are distinct.
- first uses the first displayed cover in each slot. These are Dungeon Crawler Carl, My Brilliant Friend and Assassin's Quest. That last cover is not the first volume of its series.
- covers counts every visible book. Reader 22 then shares The Story of a New Name with 29. This view gives grouped series more influence.

Every view uses all readers. The book index and genre and era distributions count each distinct pick once. Output files for each view include picks, all reader pairs and recommendations. Join the shared codes to the corresponding picks file. Codes are local to each view and build.

## Scoring and limitations

Shared-title lines join pairs with a common pick. The authors view adds different titles by a common author. The closest-match map keeps the highest positive scoring link per reader, breaking ties by ID. A link may come from either end. The deterministic spring layout is illustrative. A separate row holds isolates.

Edit WEIGHTS in analyze.py. For each component take twice the sum of the smaller counts in matching categories divided by both totals combined, with zero for absent data. Books are sets (50%). Authors are sets (20%) excluding authors of exact matches from the numerator. Genres (20%) and eras (10%) are frequency profiles. Eras are before 2000, 2000–09, 2010–19, 2020–24 and individual later years. Small lists can be sensitive to these choices. Scores are not probabilities.

Candidates receive the score of the closest reader who picked them plus 0.25 for a familiar author, 0.15 times the target list's share in that genre and 0.04 for a matching era. Exclude every already listed cover even in first-cover mode, and exclude group labels. Ties use title then code. Take three different authors. These suggestions can include later series volumes or books read outside the shortlists.
# padua-analysis
