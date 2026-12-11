#!/usr/bin/env python
"""
CLI for v_videocompile — full source build path.

WARNING: this calls run(), which deletes the compile directory first. On a host
where /usr/bin/ffmpeg is a symlink into /usr/local/src/ffmpeg_sources, that
removes the live binary. Use bin/v_videocompile (drun) unless you really mean to
rebuild from source.
"""
import sys

from v_videocompile import InstallError, VideoCompile


def main():
    V = VideoCompile()
    try:
        V.run()
    except InstallError as exc:
        print('[ERROR] : %s' % exc)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
