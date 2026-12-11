# V_Videocompile

Install ffmpeg for VEDA and VEDA subsidiaries.

## Intro

There wasn't a good, universal *nix solution to installing ffmpeg on the various
node, ingest, and worker machines. This one works for most local and AWS
instances, assuming a *nix machine.

It is not a general-purpose ffmpeg installer. It provides what VEDA actually
encodes with, and nothing else.

#### NOTE: the "impolite" full source compilation doesn't currently work. We backed off to a "polite" build that installs a pinned static build on Linux and uses brew on Darwin.

This checks for an existing ffmpeg install, and installs only when `ffmpeg`
does not already answer.

## The `py3-master` branch (Python 3.13)

`master` is the Python 2.7 line and remains untouched. `py3-master` is the port
for the Python 3.13 / Django 5.2 environment, and is what the new VEDA images
use.

### What changed in the port

| Change | Why |
| --- | --- |
| `print` statements → `print()` (14 sites) | Python 3 syntax |
| `dict.iteritems()` → `dict.items()` | removed in Python 3 |
| `platform.linux_distribution()` → read `/etc/os-release` | removed in Python 3.8, so the old call raises `AttributeError` before any install could start |
| `iter(stream.readline, b'')` → `for line in stream` | on Python 3 the sentinel is `str`, so the `b''` sentinel never matches and the loop **never terminates** — measured at 518 MB of output in 30 seconds before the probe was killed |
| downloads via `urllib` instead of `wget` | slim images do not ship `wget` |
| **the static build is pinned to 4.2.1 with a sha256 check** | see below |
| `PyYAML==6.0.3`, `nose` dropped | the Python 2 pins cannot be installed on 3.13; `nose` was only used by the old test runner |

### The pin matters

The previous `polite_buildout()` downloaded
`https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz` —
whatever upstream called "release" that day. On 2026-12-11 that URL served a
**2024-08-24** build, 41.8 MB, while production runs the **2019-09-07**
4.2.1 build, 37.4 MB. Those are different major versions with a different
libx264 inside.

That matters because encoded output depends on the libx264 build inside the
static binary: at an identical CRF, a different x264 produces different bytes.
Install with this tool and an unannounced version bump would silently change
every encoded video.

So the port pins the exact production artefact:

```
URL    https://johnvansickle.com/ffmpeg/old-releases/ffmpeg-4.2.1-amd64-static.tar.xz
sha256 93584d7bd016fa1ba484610477890e34925bdc88c6e013249bdd963a69485654
```

The checksum is verified before extraction. A mismatch raises `InstallError`
rather than installing something unexpected.

### Verified

On `python:3.13-slim-bookworm` under `linux/amd64`, from an image with no
ffmpeg:

- `v_videocompile` downloads, verifies the checksum, extracts to
  `/usr/local/src/ffmpeg_sources/ffmpeg-4.2.1-amd64-static/`, and symlinks
  `/usr/bin/ffmpeg` and `/usr/bin/ffprobe` into it
- `ffmpeg -version` → `4.2.1-static`, and `readlink -f /usr/bin/ffmpeg`
  resolves inside `ffmpeg_sources` — the same layout production uses
- a **second run is a no-op**, because `check()` finds ffmpeg already present
- `python -m unittest` passes with ffmpeg both absent and present

## Usage

### Install (the normal path)

    from v_videocompile import VideoCompile

    F = VideoCompile(
        compile_dir=${optional directory}
        )
    F.drun()

or, as a command:

    v_videocompile

`drun()` installs only when ffmpeg is missing. It is safe to re-run.

### Full source compile

    from v_videocompile import VideoCompile

    F = VideoCompile(
        compile_dir=${optional directory}
        )
    F.run()

**`run()` deletes `compile_dir` before it starts.** On any host where
`/usr/bin/ffmpeg` is a symlink into `/usr/local/src/ffmpeg_sources`, that
deletes the live binary. It then needs the source build to succeed. Prefer
`drun()`.

This software uses code of FFmpeg licensed under the LGPLv2.1 and its source can
be downloaded here:
    http://ffmpeg.org/releases/ffmpeg-3.1.1.tar.bz2

#### NOTE: Does not install on Windows machines

08.2016/@edx
