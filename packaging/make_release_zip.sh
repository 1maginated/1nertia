#!/usr/bin/env bash
# Makes the zip of a release: make_release_zip.sh v1.1.0 [folder of the repository]
# Stops when the tag and the version in branding.json differ, because the
# Update button refuses such a release.
set -euo pipefail
tag=$1
cd "${2:-.}"
version=$(python3 packaging/release_info.py version)
if [ "$tag" != "v$version" ]; then
  echo "The tag is $tag, but branding.json says $version. They have to match." >&2
  exit 1
fi
git archive --format=zip --prefix="1nertia-$version/" -o "1nertia-$version.zip" HEAD
echo "1nertia-$version.zip is ready"
