#!/bin/sh
# Install Tesseract with its Bangla data on a GitHub runner (Ubuntu). The tests read the words of drawn ads back with it
# (UT-RND-005, E2E-AD-006); they skip that on a computer without it, but never in CI.
set -eu

sudo apt-get update
sudo apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ben
tesseract --list-langs
