"""
Download and install ffmpeg if absent.

--optimized for edX VEDA instances/subsidiaries, but
could be expanded to include other use cases

Python 3 port notes
-------------------
Three things had to change beyond syntax, and each replaced a construct that
no longer exists rather than working around it:

* ``platform.linux_distribution()`` was removed in Python 3.8, so the distro is
  read from ``/etc/os-release`` instead.
* ``iter(stream.readline, b'')`` over a ``universal_newlines=True`` stream never
  terminates on Python 3 — the sentinel is ``str`` there, not ``bytes``. It is
  now an ordinary stream iteration.
* ``polite_buildout()`` used to fetch whatever johnvansickle called "release"
  that day, and needed ``wget``. It now fetches the pinned 4.2.1 static build
  over the same path and verifies its sha256, and it uses ``urllib`` so a slim
  image without ``wget`` or ``curl`` still works.

The pins matter: the encode path's output depends on the libx264 build inside
that static binary, so an unannounced version bump would change encoded bytes
at an identical CRF.
"""

import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

import yaml

home = '/usr/local/src/'

FFMPEG_VERSION = '4.2.1'
FFMPEG_ARCHIVE = 'ffmpeg-4.2.1-amd64-static.tar.xz'
FFMPEG_URL = (
    'https://johnvansickle.com/ffmpeg/old-releases/' + FFMPEG_ARCHIVE
)
FFMPEG_SHA256 = '93584d7bd016fa1ba484610477890e34925bdc88c6e013249bdd963a69485654'


class InstallError(Exception):
    """
    An error that occurs during ffmpeg install.
    """


def _is_root():
    return hasattr(os, 'geteuid') and os.geteuid() == 0


def _sudo():
    """Prefix a command with sudo only when not already root."""
    return '' if _is_root() else 'sudo '


def _linux_distro_id():
    """
    Lowercase distro id, e.g. 'ubuntu' or 'debian'.

    Replaces platform.linux_distribution(), removed in Python 3.8.
    """
    try:
        with open('/etc/os-release') as handle:
            for line in handle:
                if line.startswith('ID='):
                    return line.split('=', 1)[1].strip().strip('"').lower()
    except OSError:
        pass
    return ''


class VideoCompile(object):

    def __init__(self, **kwargs):

        self.debug = kwargs.get('debug', True)
        self.compile_dir = kwargs.get(
            'compile_dir',
                os.path.join(
                home,
                'ffmpeg_sources'
                )
            )

        self.build_repos = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.abspath(__file__)
                )),
            'build_repos.yaml'
            )
        self.build_list = None

    def run(self):
        """
        Compile everything from source, then fall back to the static build.

        WARNING: this removes ``compile_dir`` first. On a host where
        /usr/bin/ffmpeg is a symlink into that directory, the live binary is
        deleted before the rebuild starts. ``drun()`` is the entry point that
        does not do that.
        """
        if os.path.exists(self.compile_dir):
            shutil.rmtree(self.compile_dir)

        os.mkdir(self.compile_dir)

        if self.check() is True:
            return None

        # Run through compilation steps
        if self.prepare() is False:
            print('[ERROR] : FFmpeg install...'
                  'Visit https://ffmpeg.org for instructions')
            return None

        self.buildout()
        print('%s : %s' % ('ffmpeg/ffprobe installed', self.check()))
        if self.check() is True:
            print('%s : %s' % ('ffmpeg/ffprobe installed', self.check()))
            return None

        # failover to polite compile
        self.polite_buildout()
        print('%s : %s' % ('ffmpeg/ffprobe installed', self.check()))

    def drun(self):
        if self.check() is True:
            print('%s : %s' % ('ffmpeg/ffprobe installed', self.check()))
            return None

        # Run through compilation steps
        if self.prepare() is False:
            print('[ERROR] : FFmpeg install...'
                  'Visit https://ffmpeg.org for instructions')
            raise InstallError('ffmpeg installation failed')

        self.polite_buildout()
        print('%s : %s' % ('ffmpeg/ffprobe installed', self.check()))

    def check(self):
        """
        is ffmpeg already installed?
        (submerged process)
        """
        process = subprocess.Popen(
            'ffmpeg',
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            shell=True,
            universal_newlines=True
            )

        for line in process.stdout:
            if 'ffmpeg version' in line:
                return True
        return False

    def prepare(self):
        """
        Install the build dependencies for this platform.

        Returns True when the dependencies are present, False when they could
        not be installed, None when the build list is missing. A missing build
        list is not fatal for drun(): the static build needs no compile
        dependencies, so the caller falls through to polite_buildout().
        """
        if not os.path.exists(self.build_repos):
            print('[INFO] : no build_repos.yaml — source build unavailable, '
                  'using the pinned static build')
            return None

        if platform.system() == 'Linux':
            if _linux_distro_id() in ('ubuntu', 'debian'):
                return self.ubuntu_prep()
            return self.centos_prep()
        elif platform.system() == 'Darwin':
            return self.darwin_prep()
        else:
            # Build out further platform extensibility
            return False

    def ubuntu_prep(self):
        x = os.system(
            _sudo() + 'apt-get install -y yasm autoconf automake '
            'build-essential libass-dev libfreetype6-dev '
            'libsdl1.2-dev libtheora-dev libtool libva-dev libvdpau-dev '
            'libvorbis-dev libxcb1-dev libxcb-shm0-dev '
            'libxcb-xfixes0-dev pkg-config texinfo zlib1g-dev '
            'libvpx-dev'
            )

        if x > 0:
            return False
        return True

    def centos_prep(self):
        x = os.system(
            _sudo() + 'yum -y install yasm autoconf automake cmake '
            'freetype-devel gcc gcc-c++ git libtool make '
            'mercurial nasm pkgconfig zlib-devel '
            'libvpx'
            )
        if x > 0:
            return False
        return True

    def darwin_prep(self):
        """
        NOTE: I couldn't get this to work with anything other
        than brew -- in the interests of getting to done, and as
        one probably shouldn't be running this on a darwin machine
        in production, I left it.
        """
        x = os.system('brew info')
        if x > 0:
            x = os.system(
                'ruby -e "$(curl -fsSL '
                'https://raw.githubusercontent.com/Homebrew/install/master/install)"'
            )

        if x == 0:
            x = os.system(
                'brew install -y automake yasm fdk-aac git lame'
                'libass libtool opus sdl shtool texi2html'
                'theora wget x264 xvid  '
                'libvpx'
                )

        return True

    def buildout(self):
        """Compile each library listed in build_repos.yaml."""
        with open(self.build_repos, 'r') as stream:
            try:
                self.build_list = yaml.safe_load(stream)
            except yaml.YAMLError:
                print('YAML Build error')
                return None
        # run through and compile
        for library in self.build_list:
            self.run_compile(library=library)

    def run_compile(self, library):
        """
        run dependency builds
        """
        os.chdir(self.compile_dir)

        for key, entry in library.items():
            print(key)
            '''
            clone
            -or-
            curl & expand
            '''
            if 'curl' in entry['url']:
                os.system(entry['url'])
                self._EXEC(command=entry['unpack'])
            else:
                os.system('%s %s' % ('git clone', entry['url']))

            if not os.path.exists(os.path.join(self.compile_dir, entry['dir'])):
                print('[ERROR] : expansion problem')
                return None

            # Compile dependency
            os.chdir(entry['dir'])
            for c in entry['commands']:
                print('***********')
                print(c)
                print('***********')
                self._EXEC(command=c)

    def _EXEC(self, command):
        if self.debug is True:
            os.system(command)
        else:
            """
            submerged/oneline output
            """
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                shell=True,
                universal_newlines=True
                )

            """
            show process wheel
            """
            wheel = {0: '|', 1: '/', 2: '-', 3: '\\'}
            x = 0
            for _line in process.stdout:
                sys.stdout.write('\r')
                sys.stdout.flush()
                sys.stdout.write("%s : %s" % ('Buildout', wheel[x]))
                x += 1
                if x == 4:
                    x = 0

            sys.stdout.write('\n')
            process.wait()

    def _download(self, url, destination):
        """
        Fetch url to destination using urllib, so no wget/curl is needed.

        Retries on a short read: a truncated transfer would otherwise surface
        as a checksum mismatch, which reads like a supply-chain problem rather
        than the network hiccup it is.
        """
        last_error = None
        for attempt in range(1, 4):
            try:
                with urllib.request.urlopen(url, timeout=300) as response:
                    expected = response.headers.get('Content-Length')
                    with open(destination, 'wb') as handle:
                        shutil.copyfileobj(response, handle)
                actual = os.path.getsize(destination)
                if expected is not None and actual != int(expected):
                    raise InstallError(
                        'truncated download: got %s of %s bytes' % (actual, expected)
                    )
                return
            except Exception as exc:  # noqa: BLE001 - retried, then re-raised
                last_error = exc
                print('download attempt %s failed: %s' % (attempt, exc))
                if os.path.exists(destination):
                    os.remove(destination)
        raise InstallError('could not download %s: %s' % (url, last_error))

    def _verify(self, path, expected_sha256):
        digest = hashlib.sha256()
        with open(path, 'rb') as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b''):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != expected_sha256:
            raise InstallError(
                'ffmpeg archive checksum mismatch: expected %s, got %s'
                % (expected_sha256, actual)
            )
        print('checksum ok : %s' % actual)

    def polite_buildout(self):
        """
        Install the pinned static build.

        This used to download whatever the upstream "release" URL pointed at,
        which is a moving target. The pin and the checksum are what make the
        encode output reproducible.
        """

        if platform.system() == 'Linux':
            os.makedirs(self.compile_dir, exist_ok=True)
            os.chdir(self.compile_dir)

            archive = os.path.join(tempfile.gettempdir(), FFMPEG_ARCHIVE)
            print('downloading %s' % FFMPEG_URL)
            self._download(FFMPEG_URL, archive)
            self._verify(archive, FFMPEG_SHA256)

            with tarfile.open(archive) as tar:
                tar.extractall(path=self.compile_dir)
            os.remove(archive)

            extracted = os.path.join(
                self.compile_dir, 'ffmpeg-%s-amd64-static' % FFMPEG_VERSION
            )
            if not os.path.isdir(extracted):
                raise InstallError(
                    'expected %s after extraction, not found' % extracted
                )

            ff_build = os.path.join(extracted, 'ffmpeg')
            probe_build = os.path.join(extracted, 'ffprobe')

            for binary, target in ((ff_build, '/usr/bin/ffmpeg'),
                                   (probe_build, '/usr/bin/ffprobe')):
                if not os.path.exists(binary):
                    raise InstallError('%s missing after extraction' % binary)
                if os.path.lexists(target):
                    os.remove(target)
                os.system(' '.join((_sudo() + 'ln -s', binary, target)))

            for args in ([_sudo() + 'ffmpeg', '-version'],
                         [_sudo() + 'ffprobe', '-version']):
                subprocess.run(args, check=False)

        elif platform.system() == 'Darwin':
            os.system(
                'brew install ffmpeg'
                )
            os.system('brew link --overwrite ffmpeg')


def main():
    pass


if __name__ == '__main__':
    sys.exit(main())
