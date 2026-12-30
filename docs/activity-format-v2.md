# Activity format v2

Status: implemented in `backend-api` (release 1 of the activities redesign). The mobile app is **not** changed by it.

An activity is one JSON document made of **exercises** (called `steps` on the wire and in the database). In v2 every
exercise owns its skills, so one activity can cover several skills and each answer only counts for the skills it
actually tests. Documents are edited by people, so the format keeps the *child-visible content*, the *answer key* and
the *scoring rules* in separate blocks.

* Schema: `schemas/activity-content.v2.schema.json` (Draft 2020-12). Version 1 documents (no `schema_version`) stay valid.
* Examples: `test-vectors/activity-v2/` (`*.stored.json` is what is saved, `*.wire.json` is what the app receives,
  `invalid-cases.json` lists documents that must be rejected and the message they must produce).

## Document

| Field | Meaning |
|---|---|
| `schema_version` | Always `2`. Absent = version 1. |
| `slug`, `title`, `summary`, `subject`, `level_from`, `level_to`, `duration_min`, `materials`, `interests`, `recurring` | As in v1. The slug cannot be changed after the activity exists. |
| `locale`, `tags` | Optional. `locale` like `en-IN`. |
| `authoring` | Editor-only notes (`notes`, `educator_reviewed`, `reviewed_by`). **Never sent to the app.** |
| `skills` | **Derived.** The server rewrites it on every save as the skills of the enabled exercises that produce evidence. A client may send anything (or a stale copy) there; the stored value is always the derived one. |
| `steps` | 1 to 40 exercises. |

## Exercise

```jsonc
{
  "id": "q2",                         // stable, [a-z0-9_-]{1,32}; answers and evidence are keyed by it, never reuse
  "type": "numeric_input",            // one of the 13 types (below)
  "enabled": true,                    // false = hidden from children and from scoring, but kept for editors
  "title": "Add within 10",           // label for editors; not shown to the child
  "prompt": "3 + 4 = ?",
  "audio_ref": null, "media_ref": null,
  "config": { },                      // what the child sees / layout. Sent to the app.
  "key":    { "answer": 7, "tolerance": 0 },   // the answer key. NEVER sent to the app.
  "scoring": { "mode": "auto", "partial_credit": false },
  "skills": [ { "code": "MAT.NUM.ADD10", "weight": 1 } ],
  "feedback": { "hints": ["Start from 3."], "correct": "...", "incorrect": "..." }
}
```

Per type, where the fields go:

| type | `config` | `key` |
|---|---|---|
| instruction | none | none |
| media_prompt | `caption`, `alt_text` (required) | none |
| single_choice | `options` (2..8, `{id,label,media_ref}`) | `correct` (one option id) |
| multi_choice | `options` | `correct` (option ids); `scoring.partial_credit` |
| numeric_input | none | `answer`, `tolerance` |
| short_text | `max_len` | `accepted` (case-insensitive; empty = not scored) |
| sequence_order | `items` | `correct_order` (every item id once) |
| match_pairs | `left`, `right` | `pairs` (`[leftId, rightId]`) |
| audio_record | `max_seconds`, `consent_required` | none |
| photo_evidence | `optional`, `consent_required` | none |
| timer_task | `duration_sec`, `checklist` | none |
| parent_checklist | `rating_options` | none |
| reflection | `emoji_options` | none |

### Scoring and skills

* `scoring.mode`: `auto` (the server scores the answer; the default for the six auto types), `parent_rubric` (a parent
  rates it in the review; the default for `parent_checklist`), `none` (never gives evidence; the default for the rest).
* An exercise gives evidence for each skill in its own `skills` and for no other. The evidence weight is
  `base weight x independence factor x skill weight`, where the skill weight is `0 < weight <= 1` (default 1).
  A scored or rated exercise must list at least one skill.
* A disabled exercise credits nothing and is not sent to the app. Answers for it are rejected.
* Reserved, stored but not used yet: `scoring.points`, `feedback.correct`, `feedback.incorrect`, and hints after the first.

## Rules the server enforces on save (admin PUT, bundle import, publish)

JSON Schema first, then: unique exercise ids; unique option/item ids; every `key` reference points at an existing
option/item; scored exercises have a key and at least one known skill; no skill listed twice in one exercise;
`auto` only on the six auto types and `parent_rubric` only on `parent_checklist`; at least one enabled exercise and at
least one that gives evidence; top-level `skills` equals the derived list (the server fixes it before validating).
Failures return `422 content_invalid` with a `problems` list of readable lines.

## What the app receives

The server projects a v2 document back to the v1 wire shape: disabled exercises are dropped; `config` is flattened onto
the exercise; an instruction's `prompt` is sent as `text`; `feedback.hints[0]` is sent as `hint`; a parent checklist
gets `skill_code` (its first skill); `partial_credit` is passed through. `key`, `scoring`, per-exercise `skills`,
`feedback`, `title`, `authoring` and `schema_version` are not sent. Session results gain `result.steps[id].skills`
(the app ignores it).

## Images

Any exercise, option, match item (left or right), sequence item, scene actor or scene background may carry one picture:

```json
"image": { "asset": "<uuid of an uploaded asset>", "alt": "A red apple on a table" }
```

`alt` (1-200 characters) is required: it is what screen readers and the app read aloud. Pictures are uploaded by
educators and admins with `POST /v1/admin/assets?activity_id=<id>` (raw body; JPEG, PNG or WebP, up to 5 MB). The server
strips metadata, applies rotation, scales to at most 1024 px on the long side and stores a WebP, so the stored size is
small. Limits per activity: 30 images and 5 MB stored, raised to 60 images and
10 MB once the saved activity has a scene (so save the scene first, then add its pictures). An asset belongs to one activity and cannot be referenced from
another; a picture still used by the current draft or by any frozen version cannot be deleted (`409 asset_in_use`).
Image files are not supported in `content-curriculum` bundles yet (bundle import and `tools/validate.py` reject them);
they are added in the editor.

**What the app receives.** Each `image` keeps its `asset` id and `alt` and gains `sha256`, `width` and `height`
(`"missing": true` instead when the picture no longer exists, in which case the app shows the text), and the activity (`GET /v1/activities/{id}`) and every session response carry a top-level manifest:

```json
"images": [ { "id": "<uuid>", "url": "https://...", "sha256": "...", "bytes": 18342,
              "width": 800, "height": 600, "content_type": "image/webp" } ]
```

The app downloads every `url` when the activity loads and caches the file by `sha256` (the content never changes for a
given hash, so a cached copy is always valid). `url` is a short-lived signed link (default one hour): refetch the
activity for fresh links rather than storing them. Images are never needed to score an answer.

The mobile app (`lib/models/images.dart`, `lib/core/image_store.dart`) matches each `image.asset` to the manifest entry
with the same `id`, downloads the pictures of the child-visible exercises in the background as soon as the activity
loads, checks every file against its `sha256`, and keeps it in the app's cache folder named by that hash (trimmed to
about 150 MB, oldest first). Signed links never carry the sign-in token. A picture that is missing, fails to download or
fails the hash check is simply not shown: option, item and match labels are always shown as text next to or instead of
the picture, and a step picture falls back to its `alt` text, so an exercise can always be answered.

## Interactive scenes (`config.scene`)

An optional object on a step that says how to show it with things to tap and drag. The step keeps its type, its options,
its `key` and its answer format, so scoring, evidence and older apps are unaffected: a client that does not know scenes
shows the ordinary step. The schema version stays 2.

| template | step type | the child | answer (unchanged) |
|---|---|---|---|
| `count_and_tap` | numeric_input | taps each picture to count it | the number |
| `tap_to_choose` | single_choice | taps one picture | option id |
| `pick_all` | multi_choice | taps every right picture | option ids |
| `sort_into_groups` | multi_choice | drags pictures into two bins | ids dropped in `select_bin` |
| `drag_to_target` | match_pairs | drags each left item onto a right one | `[leftId, rightId]` pairs |
| `word_search` | short_text | finds words in a letter grid | each found step's word |
| `put_in_order` | sequence_order | drags or taps pictures into numbered places | item ids in order |
| `story_math` | numeric_input | acts out an add, take-away or equal-groups story | the number |
| `tap_to_learn` | instruction | taps stickers on a picture to read what each one is | nothing (one tap enables Next) |

Fields: `scene_version` (1) and `template` are required. `layout` (`scatter`, `row`, `grid`, `bins_bottom`, `two_sides`, `number_line`),
`background: {image}` and `motions` (`enter: pop_in`, `on_tap: bounce|wiggle|pulse`) are optional. Every template but
`word_search` has `actors` (at most 16): `{id, role, label, ref?, count?, picture_brief?, image?}`, where `role` is
`counted`, `choice`, `draggable`, `target` or `decoration`, and `ref` is the option or pair-side id the actor stands for.
`picture_brief` tells an author what to draw. `image` is an ordinary activity picture. The label is always shown when a
picture cannot be, and dragging must have a tap-to-place alternative.

`sort_into_groups` adds `bins` (exactly two `{id, label}`) and `select_bin`. `put_in_order` uses one `draggable` actor per item (at most 8); with `layout: number_line` it may add
`line: {start, end}`, the words for the two ends. `story_math` adds `story: {operation}`: `add` (2 or 3 `counted`
actors, one per group), `take_away` (one `counted` actor and `take`, how many leave) or `equal_groups` (one `counted`
actor, its `count` in each group, and `groups`, 2 to 6). It shows at most 24 pictures and `count` may be 1.

`tap_to_learn` is the only template for an `instruction` step and is never scored. Its `actors` are 2 to 8 `sticker` actors, each with a
`label` and `info` (1 to 400 characters, what the child reads when tapping it), optionally `x` and `y` (0 to 1, a place on the
background; both or neither, otherwise the app spaces the stickers evenly) and an `image`. A sticker has no `ref`. The app
asks the child to tap a picture; a client that does not know the template shows the ordinary step text.

`word_search` adds `grid: {cells}` (4 to 10 rows
and columns; a cell is one letter as a reader sees it, so a Hindi consonant keeps its vowel sign) and `words` (1 to 8
`{step_id, word, row, col, direction}`, direction `right`, `down` or `down_right`).

The server checks on save that the scene agrees with the step: every option or pair side has exactly one actor; the
counted picture's `count` (2 to 12) equals `key.answer` with tolerance 0; at most 8 choices and 5 pairs; the grid spells
every word; each word is an accepted answer of an enabled `short_text` step that is in no other word search and has no
scene of its own; at most 8 items to order; every sticker has a label and info; and the story's result equals `key.answer` with tolerance 0.

Reading aloud is not part of the format: the app can read any step's question and choices with the device's voice.

**A scene never carries an answer key**, because it is sent to the app. For right or wrong at once the server adds a
scrambled `check` to the step itself, outside the scene (`client-guide.md`, "Right or wrong at once"). Two answers are visible by their nature: how many counted pictures there are, and the
words of a word search.

## Upgrading v1 documents

There is no database migration. A v1 document is upgraded in memory on every read by `upgrade_step` (idempotent): `text`
becomes `prompt`, option and layout fields go into `config`, answer fields go into `key`, `hint` becomes
`feedback.hints[0]`, `scored: false` becomes `scoring.mode: "none"`, a parent checklist's `skill_code` becomes its
skill, and an auto-scored exercise with no skills of its own gets all of the activity's skills (what v1 did at run time).
`content-curriculum/tools/migrate_v2.py` performs the same rewrite on the repo files.

## Versions and the source of truth

The database is the source of truth once an editor exists; `content-curriculum` is seed content. Editing a published
activity (`PUT /v1/admin/activities/{id}/definition`) creates a new version; sessions keep the version they started
with, so changing a key never re-scores a past session.
