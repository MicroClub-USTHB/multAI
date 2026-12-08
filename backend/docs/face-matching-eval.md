# Face-matching evaluation

How we measure how often the photo worker sends a photo to the wrong person or misses the right one, and how the match threshold should be chosen. Tracks MicroClub-USTHB/multAI#111.

The harness lives in `backend/eval/face_matching/`. It is **not** part of `make test` or CI: it needs the model weights and a labelled dataset, and it is slow. Its metric code is unit-tested without a model in `tests/unit/test_eval_face_matching.py`, which does run in `make test`.

## What it measures, and why not LFW accuracy

The worker does open-set 1:N search. For each face in an event photo it asks which enrolled member this is, if any. Most faces in event photos belong to people who aren't enrolled, so "nobody" has to be a normal answer. Pair benchmarks like LFW measure 1:1 verification, and `buffalo_l` nearly saturates them, so they can't answer this question. The harness reports them only for comparison.

The protocol, repeated over `--seeds` random splits:

1. Identities with at least K+1 images can be enrolled. Each is enrolled from K images (K defaults to `MIN_ENROLL_IMAGES` = 3), and its other images are probes.
2. For each gallery size N, N enrollable identities are sampled as the enrolled members.
3. **Mated probes** are the probe images of those N members. **Non-mated probes** (strangers) are every image of the other identities: identities with fewer than K+1 images, and enrollable identities not sampled into this gallery.
4. Every probe is searched against the gallery by exact cosine distance (pgvector `<=>`, `1 − a·b/(|a||b|)`) and matches when the distance is ≤ the threshold. The harness searches exactly. Production has an HNSW (approximate) index on `users.face_embedding` (migration `9ec59aeb192b`). Since matching is limited to an event's participants, Postgres likely filters by participants and compares them exactly, but this isn't measured.

### It runs the production code

- Probes go through `FaceEmbeddingService.detect_faces`, the method the photo worker calls. Production's own `FaceEmbedding` settings (model `buffalo_l`, detector 640×640) apply unless you override `--providers`.
- The service's insightface model is wrapped in a recorder, so the harness also keeps the raw faces (bbox, `det_score`, embedding, in the model's order). The enrollment variants need them.
- **Parity check:** before computing any metric, the harness re-enrolls `--parity-samples` identities through the real `compute_average_embedding` and checks that its own `current` strategy gives the same vector (it also checks that both reject the same enrollments). If they differ, the run aborts.
- Results are cached per image (sha256 of the bytes + model + detector size + a hash of `app/service/face_embedding.py`, so editing it forces re-extraction), so re-runs and threshold sweeps don't run the model again.

### Probe face selection

- With `labels.csv` (`path,identity,x1,y1,x2,y2`), the probe is the detected face with the highest IoU with the labelled box. If no detected face reaches IoU 0.3, the photo counts as a detection miss.
- Without labels, the probe is the face nearest the image centre. That suits public datasets, whose images are centred crops.

### Enrollment strategies (`--strategies`, or `all`)

| name | which face per enrollment image | how K images are combined |
|---|---|---|
| `current` (production) | `faces[0]` | mean of raw embeddings |
| `largest_face` | largest bbox | mean of raw embeddings |
| `most_confident` | highest `det_score` | mean of raw embeddings |
| `normed_mean` | `faces[0]` | mean of L2-normalized embeddings |
| `multi_vector` | `faces[0]` | keep K vectors; the closest one counts |
| `largest_normed_mean` | largest bbox | mean of L2-normalized embeddings |
| `largest_multi_vector` | largest bbox | keep K vectors; the closest one counts |

Every strategy refuses an enrollment the way the API does (HTTP 400), when any enrollment image has no face. An identity that fails to enroll has no template, so its photos are counted as strangers' photos.

### Search scope (all members vs. event participants)

Production searches only the members who joined the photo's event (MicroClub-USTHB/multAI#129), so the gallery is an event's participant count, not every enrolled member. Pass typical participant counts to `--gallery-sizes` (and the member count for the worst case). Read both from the database (read-only):

```sql
SELECT count(*) FROM users WHERE face_embedding IS NOT NULL AND deleted_at IS NULL;

SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY n) AS median, max(n)
FROM (SELECT count(*) AS n FROM event_participants GROUP BY event_id) t;
```

## Metrics reported

Every `report.md` includes this glossary. A match means the face's distance to the closest member is ≤ the threshold.

| Metric | Meaning | Good is |
|---|---|---|
| **FPIR** | Share of strangers' faces matched to a member. Each one is a stranger's photo sent to a member. **This is the main privacy metric.** | low |
| **misID rate** | Share of members' faces matched to the wrong member. This is also a privacy leak, and FPIR doesn't count it. | low |
| **FNIR** / TPIR | Share of members' faces not matched to their owner (no match, or the wrong member) / matched to their owner. | low / high |
| **no-match rate** | Share of members' faces whose closest member is farther than the threshold. | low |
| **FNIR end-to-end** | FNIR that also counts members' photos where the detector found no labelled face. | low |
| **FDR** | Share of all matches that go to the wrong person, on the dataset's probe mix and at assumed shares p of member faces in real photos (`--mated-shares`). | low |
| **threshold @ FPIR x** | The largest threshold whose measured FPIR is ≤ x, computed exactly from the sorted stranger distances. *resolution-limited* means there are fewer than 1/x strangers, so the target can't be measured. | — |
| **EER** | The threshold where FPIR = FNIR. A summary number, not an operating point. | low |
| **rank-k (CMC)** | Closed-set: share of members' faces whose owner is among the k closest members, ignoring the threshold. | high |
| **distance distributions** | Percentiles of the genuine distance (face to own template), the stranger-to-closest-member distance, and a 1:1 impostor sample. | — |
| **margin** | Distance to the 2nd-closest member minus distance to the closest. Small margins mean ambiguous matches. | high |
| **d′** | Separation of the genuine and impostor distributions. | high |
| **FTE** | Failure-to-enroll rate. | low |
| **detection miss rate** | Share of probe photos where the labelled face wasn't found. | low |
| **single-face / multi-face** | Every operating point is also split by the probe photo's face count. Single-face photos are the ones production auto-approves and notifies on. | — |
| **1:1 TAR @ FAR, ROC AUC** | Verification view, for comparison with published numbers only. | high |
| **worst identities** | Members who attract the most strangers at the production threshold ("hubs"), and members with the highest FNIR. | — |

Each metric is reported as mean ± std over seeds. FPIR, misID and FNIR also get a 95% Wilson interval on counts pooled over seeds. The operating points are the production threshold (`PHOTO_WORKER_SIMILARITY_THRESHOLD`, read from `app/worker/photo_worker/settings.py`), the thresholds in `--extra-thresholds`, and the threshold that meets each `--target-fpirs` value.

## Running it

Run from `backend/`. The first run downloads the `buffalo_l` weights (about 290 MB) into `~/.insightface`, the same way production does. Keep `--out` and the cache outside the repo, because they hold embeddings. `backend/eval/.gitignore` is a second safety net.

### Public dataset first: LFW

LFW is in the right layout already (`lfw/<Name>/<Name>_0001.jpg`, 250×250 centred faces): 5,749 identities, about 610 of them with ≥ 4 images (enrollable at K=3). LFW is easy (mostly frontal, well-lit celebrity photos), so treat its numbers as a best case and a check that the pipeline works. Then repeat on a harder set with pose and quality variation, after checking that its licence allows our use.

```bash
mkdir -p ~/face-eval/data && cd ~/face-eval/data
curl -L -o lfw.tgz https://ndownloader.figshare.com/files/5976018   # mirror used by scikit-learn
tar xzf lfw.tgz
```

```bash
cd backend
uv run python -m eval.face_matching \
  --data ~/face-eval/data/lfw --out ~/face-eval/results/lfw-k3 \
  --k 3 --gallery-sizes 50,300,all --seeds 5 --strategies all \
  --providers CPUExecutionProvider
```

Replace `50,300` with the participant and member counts from the SQL above. Add `--limit-identities 200 --seeds 1` for a quick smoke run.

### MicroClub opt-in set

- Only photos of members who opted in **in writing**. Keep them in the private MinIO bucket or on an encrypted drive. Never commit images, embeddings, face crops or results.
- `labels.csv` has a `role` column: `enroll` for a selfie (it builds the template, like the app's enrollment) and `probe` for a face in an event photo. With roles, the selfies replace the random K-image split. A person with event photos but no selfies counts as a stranger.

Event photos come unlabelled. Detection statistics need no labels:

```bash
# Faces per photo, face sizes, and faces the production 640x640 detector misses
# compared with 1280x1280.
uv run python -m eval.face_matching.photos stats --data <photos> --out <out>/stats \
  --cache-dir <cache> --det-sizes 640,1280
```

Measuring FPIR/FNIR needs a hand-made `labels.csv`:

- one `enroll` row per selfie (no box);
- one `probe` row per face in an event photo, with its box. Give every face that isn't an opted-in member its own identity (for example `stranger_0001`), so it counts as a stranger.

Then run the main command with `--data <root> --labels <root>/labels.csv`. If the face model helps with labelling (for example by clustering its embeddings), check every face by eye. Otherwise the model's own mistakes become "ground truth" and hide exactly the errors the eval should find.

### Output (`--out`)

| file | content |
|---|---|
| `report.md` | config, glossary, data-quality table, one table of operating points per strategy × gallery size, threshold-free metrics, a strategy comparison at each target FPIR, plots |
| `summary.json` | every metric with mean/std/min/max over seeds, the pooled CIs, and the full seed-0 result |
| `metrics_per_seed.json` | every metric for every (strategy, gallery size, seed) |
| `operating_points.csv` | the operating-point tables as CSV |
| `det_curve.csv` | FPIR, FNIR, misID, no-match, FNIR e2e and FDR on a 0–1.2 threshold grid for every run |
| `run_config.json` | exact command, git SHA, model, detector size, providers, dataset stats, parity result |
| `det_gallery_*.png`, `rates_vs_threshold_<strategy>.png`, `distances_<strategy>_gallery_*.png` | DET curves for every strategy at each gallery size; error rates against threshold and distance histograms for the production strategy |

## Results

> **These results predate two production changes and need a re-run.** They were measured with images passed to InsightFace in RGB order; production now passes BGR, as the models expect (MicroClub-USTHB/multAI#127). Matching is also now limited to event participants (#129). The cache key includes the production code, so the next run re-extracts everything.

### LFW, partial run (2026-11-30)

**Data:** a random subset of LFW: 4,556 images of 2,152 people, of whom 238 have ≥ 4 images and can be enrolled at K=3. These are the identities that were fully extracted when the full run was postponed. The order is a seeded random sample, so the subset isn't alphabetical. Gallery sizes are 50 and 238 ("all"; 300 was requested and capped at 238). There are 5 seeds per gallery size, and git SHA `4c3c3bc` (harness uncommitted).

**Parity:** 50 identities were re-enrolled through production `compute_average_embedding`, with max |diff| 0.0.

**Data quality:** failure to enroll 0.17%, detection misses 0.07%, single-face probe photos 81%.

```bash
uv run python -m eval.face_matching --data ~/face-eval/data/extracted/lfw \
  --out ~/face-eval/results/lfw-k3-cached --cache-dir ~/face-eval/cache \
  --k 3 --gallery-sizes 50,300,all --seeds 5 --strategies all \
  --providers CPUExecutionProvider --parity-samples 50 --cached-only
```

**Production method (`current`), mean over 5 seeds:**

| gallery | threshold | FPIR | misID | FNIR | note |
|---|---|---|---|---|---|
| 50 | 0.5 (production) | 0% | 0% | 1.44% | |
| 238 | 0.5 (production) | 0.008% (1 face in ~12,000; pooled 95% CI 0.001–0.047%, too narrow because seeds reuse the same images) | 0% | 1.35% | see below |
| 238 | 0.6 | 0.075% | 0% | 0.34% | |
| 238 | 0.612 (FPIR ≤ 0.1%) | 0.083% | 0% | 0.29% | |
| 238 | 0.712 (FPIR ≤ 1%) | 1.0% | 0% | 0.10% | |

- **The gap between scores is wide.** The median genuine distance is 0.26 (p99 0.51). The median distance from a stranger to the closest member is 0.82 (p1 0.71). Rank-1 is 99.99%. The 1:1 verification metrics are saturated (AUC 1.0), as expected on LFW.
- **The one false match at 0.5 comes from `faces[0]` enrollment.** One of Bob Hope's enrollment photos (`Bob_Hope_0002.jpg`) contains two faces, and `faces[0]` is Jane Russell's. His averaged template therefore partly contains her face, and her photo matches him at distance 0.495. On this data, 7.8% of multi-face photos have `faces[0]` ≠ the labelled person. In the app, the same thing happens when a selfie shows someone in the background.
- **Picking the largest face removes this false match**, but `largest_face` has its own false match at 0.485 (`Franco_Dragone_0002.jpg` → Celine Dion, likely the same shared-photo effect; not checked). `largest_normed_mean` had 0 false matches at 0.5 in all seeds, at the cost of slightly higher FNIR (1.95% vs 1.35%).
- **Normalizing before averaging (`normed_mean`) makes no measurable difference.**
- **Keeping K separate vectors (`multi_vector`, `largest_multi_vector`) is clearly worse for privacy** at a gallery of 238: FPIR at 0.5 is about 0.11%, more than 10× the production method. A single bad enrollment vector (wrong face, near-duplicate photo) is no longer diluted by the mean, and the threshold for FPIR ≤ 0.1% drops to about 0.49–0.50. At gallery 50 it is slightly better on FNIR. Don't adopt it without a check on which face each vector comes from.

**What this does and doesn't show.** LFW is easy (frontal, well-lit celebrity photos), and 238 members is a small gallery. On this data, 0.5 is conservative: it misses about 1.4% of members' photos, and a threshold around 0.6 would still keep FPIR under 0.1%. But the result shows how a template gets poisoned with someone else's face. It doesn't justify raising the threshold; that needs the MicroClub opt-in set (real selfies and event photos) and the real gallery sizes.

### MicroClub event photos, detection only (2026-11-30)

**Data:** 472 photos from one event camera folder ("Cam 250D"), 6000×4000 JPEGs, used with members' written consent. The photos and embeddings stay outside the repo (`~/face-eval/`). The photos are unlabelled and no selfies were provided, so **FPIR and FNIR were not measured on this set**. Labelling was skipped for now.

```bash
uv run python -m eval.face_matching.photos stats --data "<photos>/Cam 250D" \
  --out ~/face-eval/results/microclub/stats --cache-dir ~/face-eval/cache-microclub \
  --providers CPUExecutionProvider --det-sizes 640,1280
```

| | detector 640×640 (production) | detector 1280×1280 |
|---|---|---|
| faces found | 1,300 | 1,392 |
| photos with 0 / 1 / ≥2 faces | 4 / 258 / 210 | 6 / 255 / 211 |
| most faces in one photo | 28 | 51 |
| median face width, detector pixels | 49 | 89 |
| faces < 16 px at the detector | 182 (14%) | 48 (3%) |
| faces 16–24 px at the detector | 113 (9%) | 106 (8%) |
| det_score p5 / median | 0.57 / 0.83 | 0.59 / 0.78 |

- **The production detector size misses 8.7% of the faces found at 1280** (121 of 1,392). This is measured against the 1280 detections, not against hand-checked faces, so some of the 121 may be false detections and the true miss rate is likely somewhat lower. These are mostly small faces in crowd shots: median width 94 px in the original photo. Those people never get their photo.
- **Photos are shrunk about 9× before detection** (6000 px → 640 px). At 640, 23% of detected faces are under 24 px wide. Embeddings from faces that small are unreliable, and on these photos they are the most likely source of wrong matches. A labelled set is needed to measure it.
- **55% of photos have exactly one face,** so production auto-approves them and notifies the matched member with no review. Running the detector at 1280 would move only 4 photos from the single-face path to the group path.

- **Takeaway for the detector-size decision:** 1280 finds 7% more faces and makes every face about 2× larger at the detector, at about 1.4× the time per photo on this machine (0.5 vs 0.7 photos/s on CPU, including decoding the 24 MP JPEG). Whether that also lowers wrong matches needs the labelled set.

## Decisions

_To be recorded from the results:_

- Target FPIR at our gallery size, and the `PHOTO_WORKER_SIMILARITY_THRESHOLD` that meets it, with its FNIR.
- Single-face auto-approval: keep it, or route single-face photos through pending approval if no threshold gives an acceptable FNIR at the target FPIR.
- Enrollment method: which face, normalization, and one vector or several.
