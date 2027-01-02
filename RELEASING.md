# Releasing a new version

1. In a pull request, set the new number in `branding.json` (like `1.1.0`), say what changed in `FORK.md`, and merge.
2. On GitHub, open **Releases > Draft a new release**. Type the tag `v1.1.0` and pick **Create new tag**, paste what's new,
   and press **Publish release**.
3. Wait a minute and reload the page. `1nertia-1.1.0.zip` should be listed under **Assets**.

That's all: the Update button shows up for everyone the next time they open 1nertia, with your text in it.

- **No zip after a few minutes?** Open the **Actions** tab to see why. Usually the tag and `branding.json` don't match.
  You can also make the zip with `packaging/make_release_zip.sh v1.1.0` and attach it by hand. The name has to be exact.
- **Not ready for everyone?** Tick **Set as a pre-release**. The button ignores those, and drafts.
- **Something's wrong with a release?** Publish a fixed one with a higher number. The button never goes back to a lower one.

## When the button can't do it

Some changes need `install.py`, so for that one version the button sends people to the download page:

- a change in `1nertia.lua` or `1nertia_Free.py`, which live in Resolve's Scripts folder
- a new or higher requirement in `requirements.txt` that someone doesn't have yet
- code that needs a newer Python than theirs

## Trying the button before a release

    python tests/try_update.py
    python tests/try_update.py --broken
    python tests/try_update.py --damaged

Each opens a separate copy of 1nertia with a made-up next version. Your installed one isn't touched.

## What protects people

The app only downloads from this repository's releases, over HTTPS, and the file has to match the SHA-256 that GitHub
lists for it. Someone who gets into the GitHub account could still publish a bad version, so keep two-factor sign-in on.
