#!/bin/sh
# Downloads the public test files (about 250 MB) into data/, which git ignores. Run once from the repo folder.
set -e
mkdir -p data
[ -d data/corpus ] || git clone https://github.com/veraPDF/veraPDF-corpus data/corpus
git -C data/corpus checkout -q bb75f4f0073d9350dfd058c0162a367e6fadf25e
uv run python scripts/index.py
