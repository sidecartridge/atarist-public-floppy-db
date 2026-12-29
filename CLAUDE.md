# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A PR-driven submission pipeline for the SidecarTridge Multi-device Atari ST floppy database. The repo does **not** store floppy images long-term: a PR adds one or more `.st` files to the repo root, and on merge a GitHub Action uploads them to S3 (`ataristdb.sidecartridge.com`), updates the remote CSV database, and deletes the images from the repo. The only persistent data in git is the two index files, `images_crc32.csv` and `images.log`.

There is no build or lint. The scripts are Python 3 without an extension (only dependency: `boto3`); run them with `python3 ./<script>`. Run the tests with `python3 -m unittest discover tests`: they use a fake S3 and need neither `boto3` nor keys. `tests.yml` runs them on PRs, except PRs that only add disks.

## Pipeline (both workflows and all four scripts)

`validate_submission` reads the PR body: one block of `Filename:`, `Name:`, `Description:` and `Category:` lines per disk, where a repeated field starts the next disk. It holds the rules for the fields. `Description:` is required but not stored: another project reads it from the PR. With none of the other three fields, the PR is a maintenance PR (`is_floppy=false`) and all processing is skipped; with only some, it fails. So a code or docs PR body must not contain lines that start with those three names.

1. **`process_pr.yml`** (on PR open/edit/push): for floppy PRs, checks the fields, that the PR adds exactly the listed images and changes nothing else, and that no published image uses the name. Nothing is uploaded.
2. **`post-merge.yml`** (on push to `main`, or by hand with a merged PR's number): runs only for merge commits, one run at a time (`concurrency` with `queue: max`), and works on the latest `main`. It looks up the PR, repeats the checks for every disk (a run by hand does not check which files the PR changed), and only then writes to S3:
   - `calc_crc32 <filename>` prints `new <filename>` and adds a row to `images_crc32.csv`, or prints `stored <existing filename>` if the same content is already there. It refuses a name that another image uses, ignoring case.
   - `upload_image <filename> MISC` runs only for `new` images. For the others, the DB entry points to the stored file.
   - `append_floppy <title> <stored filename> <category> [...]` takes all the disks at once. It adds each to `db/<first letter of the title>.csv` (sorted by title) and `db/_.csv` (newest first, at most 300), after writing `.bak` copies, and appends to `images.log`. It skips an entry that is already there with the same title, category and file, so a failed run can be repeated.
   - The images are `git rm`'d and the index files are pushed to `main` as `Add <title>` or `Add <n> disks`.

If a disk is refused after the merge, nothing is published, but its image stays on `main` until someone deletes it.

The remote DB CSVs are `;`-delimited, fully quoted, 6 columns: `title;value1;timestamp;value3;category;file_path`. Released devices and other projects read them, so don't change the columns or move `db/` or `MISC/`. Rows with fewer than 6 columns are silently dropped on rewrite.

Text from a PR must reach the scripts only through environment variables or the file that `validate_submission` writes, never through `${{ }}` inside a `run:` or `script:` block.

## Gotchas

- The tests don't cover the steps inside the workflows. After changing them, replay the steps locally with a fake `boto3`.
- Cloudflare caches the public CSVs for up to 4 hours. Add a query string (`?c=1`) to read the current file.
- Running `append_floppy` or `upload_image` locally writes to the **production** S3 bucket. Never commit or print AWS credentials.
- `calc_crc32` changes `images_crc32.csv` as a side effect, so don't run it on a test file without reverting the CSV afterwards.
- `.history/` is a gitignored editor local-history folder; ignore it.
