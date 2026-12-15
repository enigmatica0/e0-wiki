#!/usr/bin/env python3
"""Screenshot gallery: build scenes on a throwaway test server, photograph them with the real headless client, write
a wiki gallery page and its images. See tools/gallery/README.md (spec format, requirements).

usage: gallery.py SPEC.toml --server-release DIR [--client-pack DIR] [options]
"""
import argparse, fcntl, math, os, re, shutil, signal, subprocess, sys, time, tomllib, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
WIKI = os.path.dirname(os.path.dirname(HERE))
WS = os.path.dirname(WIKI)   # the workspace holding the checkouts (tc-mp-port, sources/cache)
MAVEN = 'https://repo1.maven.org/maven2/'
NATIVES = [('org/lwjgl/lwjgl/lwjgl-platform/2.9.3/lwjgl-platform-2.9.3-natives-linux.jar', True),
           ('net/java/jinput/jinput-platform/2.0.5/jinput-platform-2.0.5-natives-linux.jar', True),
           ('net/java/jinput/jinput/2.0.5/jinput-2.0.5.jar', False),
           ('net/java/jutils/jutils/1.0.0/jutils-1.0.0.jar', False)]
XRANDR = """#!/bin/sh
# stand-in for `xrandr -q` on the Xvfb display (LWJGL 2 parses it to list display modes)
cat <<'OUT'
Screen 0: minimum 1 x 1, current {w} x {h}, maximum {w} x {h}
default connected primary {w}x{h}+0+0 0mm x 0mm
   {w}x{h}      60.00*+
OUT
"""
OPTIONS = """music:0.0
sound:0.0
viewDistance:{view}
guiScale:0
particles:2
bobView:false
fpsLimit:0
difficulty:0
fancyGraphics:true
ao:true
clouds:false
lastServer:
lang:en_US
"""
CAMERA = 'GalleryCam'


def log(*a):
    print('[gallery]', *a, flush=True)


def find_java8():
    for j in ('/usr/lib/jvm/java-8-openjdk/jre/bin/java', '/usr/lib/jvm/java-8-openjdk/bin/java'):
        if os.path.exists(j):
            return j
    sys.exit('Java 8 not found (set JAVA8)')


def find_javac():
    for j in (shutil.which('javac'), '/usr/lib/jvm/java-21-openjdk/bin/javac', '/usr/lib/jvm/java-17-openjdk/bin/javac'):
        if j and os.path.exists(j):
            return j
    sys.exit('javac (JDK 11+) not found (set JAVAC)')


# ---------------------------------------------------------------- spec

def vec(v, n=3):
    if not isinstance(v, (list, tuple)) or len(v) != n:
        raise ValueError(f'expected {n} numbers, got {v!r}')
    return [float(x) for x in v]


def load_spec(path):
    with open(path, 'rb') as f:
        s = tomllib.load(f)
    d = s.get('defaults', {})
    entries = []
    for e in s.get('entry', []):
        m = dict(d)
        m.update({k: v for k, v in e.items() if k != 'camera'})
        m['camera'] = dict(d.get('camera', {}), **e.get('camera', {}))
        for k in ('id', 'name'):
            if k not in m:
                raise ValueError(f'entry without {k}: {e}')
        entries.append(m)
    ids = [e['id'] for e in entries]
    if len(set(ids)) != len(ids):
        raise ValueError('duplicate entry ids')
    s['entries'] = entries
    return s


def blockref(b):
    b = str(b)
    if not re.fullmatch(r'[A-Za-z0-9_.$]+(:\d+)?', b):
        raise ValueError(f'bad block {b!r}')
    return b


def layout(spec):
    """Each entry's anchor (the ground block under the scene's 0, 0, 0 is at anchor y): a row along +x."""
    ox, oz = spec.get('origin', [20000, 20000])
    y = int(spec.get('y', 100))
    step = int(spec.get('spacing', 40))
    return {e['id']: (int(ox) + i * step, y, int(oz)) for i, e in enumerate(spec['entries'])}


def scene_commands(spec, e, anchor):
    """Console commands (without the "gal ID" prefix) building one entry's scene."""
    dim = int(spec.get('dimension', 0))
    ax, ay, az = anchor
    cmds = []
    r = int(e.get('floor', 2))
    if r >= 0:
        base = e.get('base')
        if base:
            cmds.append(f'fill {dim} {ax - r} {ay - 1} {az - r} {ax + r} {ay - 1} {az + r} {blockref(base)}')
        cmds.append(f'fill {dim} {ax - r} {ay} {az - r} {ax + r} {ay} {az + r} {blockref(e.get("ground", "2"))}')
    for op in e.get('place', []):
        notify = ' notify' if op.get('notify') else ''
        if 'gen' in op:
            x, y, z = (int(v) for v in vec(op.get('at', [0, 1, 0])))
            args = ' '.join(str(int(a)) for a in op.get('args', []))
            meth = f' method={op["method"]}' if 'method' in op else ''
            cmds.append(f'gen {dim} {ax + x} {ay + y} {az + z} {op["gen"]} {int(op.get("seed", 1))} {args}{meth}'.rstrip())
        elif 'column' in op:
            x, y, z = (int(v) for v in vec(op['at']))
            for i, b in enumerate(op['column']):
                cmds.append(f'set {dim} {ax + x} {ay + y + i} {az + z} {blockref(b)}{notify}')
        elif 'to' in op:
            (x0, y0, z0), (x1, y1, z1) = ([int(v) for v in vec(op['from'])], [int(v) for v in vec(op['to'])])
            cmds.append(f'fill {dim} {ax + x0} {ay + y0} {az + z0} {ax + x1} {ay + y1} {az + z1} {blockref(op["block"])}')
        elif 'block' in op:
            x, y, z = (int(v) for v in vec(op['at']))
            cmds.append(f'set {dim} {ax + x} {ay + y} {az + z} {blockref(op["block"])}{notify}')
        else:
            raise ValueError(f'{e["id"]}: unknown place op {op}')
    lr = int(e.get('light_radius', 8))
    cmds.append(f'light {dim} {ax - lr} {ay - 2} {az - lr} {ax + lr} {min(ay + 24, 255)} {az + lr}')
    return cmds


def camera_pose(e, anchor):
    """Feet position, yaw and pitch of the camera player for an entry."""
    c = e['camera']
    tx, ty, tz = vec(c.get('target', [0, 1, 0]))
    tx, ty, tz = anchor[0] + 0.5 + tx, anchor[1] + ty, anchor[2] + 0.5 + tz
    dist, height, ang = float(c.get('dist', 5)), float(c.get('height', 2)), math.radians(float(c.get('angle', 0)))
    # angle 0: camera on the +z (south) side looking north; positive angles go round towards +x (east)
    ex, ey, ez = tx + dist * math.sin(ang), ty + height, tz + dist * math.cos(ang)
    dx, dy, dz = ex - tx, ey - ty, ez - tz
    yaw = math.degrees(math.atan2(dx, -dz))
    pitch = math.degrees(math.atan2(dy, math.hypot(dx, dz)))
    if 'pitch' in c:
        pitch = float(c['pitch'])
    return ex, ey - 1.62, ez, yaw, pitch


# ---------------------------------------------------------------- build

def build_mod(tc, out_zip, work):
    javac = os.environ.get('JAVAC') or find_javac()
    lib = f'{tc}/build/lib/server-all-mcp.jar'
    for p in (lib, f'{tc}/an/server_reobf.tsv', f'{tc}/tools/bin/Remap2.class'):
        if not os.path.exists(p):
            sys.exit(f'missing {p} (the tc-mp-port toolchain: tools/build.sh once)')
    cls = f'{work}/modcls'
    os.makedirs(cls, exist_ok=True)
    subprocess.run([javac, '-nowarn', '-encoding', 'UTF-8', '--release', '8', '-cp', lib, '-d', cls, f'{HERE}/mod/mod_E0Gallery.java'],
                   check=True)
    subprocess.run(['java', '-cp', f'{tc}/tools/bin:{tc}/dl/lib/*', 'Remap2', f'{tc}/an/server_reobf.tsv', out_zip, f'lib:{lib}', cls],
                   check=True, stdout=subprocess.DEVNULL)
    shutil.rmtree(cls)


def make_server(rel, d, port, seed, mod_zip):
    os.makedirs(d)
    shutil.copy(f'{rel}/minecraft_server.jar', d)
    shutil.copytree(f'{rel}/mods', f'{d}/mods', symlinks=True)
    if os.path.isdir(f'{rel}/overrides'):
        shutil.copytree(f'{rel}/overrides', d, dirs_exist_ok=True, symlinks=True)
    shutil.copy(mod_zip, f'{d}/mods/E0Gallery-server.zip')
    props = open(f'{rel}/defaults/server.properties').read() if os.path.exists(f'{rel}/defaults/server.properties') else ''
    set_ = {'server-port': port, 'online-mode': 'false', 'white-list': 'false', 'level-seed': seed, 'view-distance': 6,
            'spawn-monsters': 'false', 'spawn-animals': 'false', 'spawn-npcs': 'false', 'gamemode': 1, 'level-name': 'world',
            'motd': 'gallery', 'enable-query': 'false', 'enable-rcon': 'false', 'allow-flight': 'true'}
    lines = [l for l in props.splitlines() if l.split('=', 1)[0] not in set_]
    lines += [f'{k}={v}' for k, v in set_.items()]
    open(f'{d}/server.properties', 'w').write('\n'.join(lines) + '\n')


def fetch(cache, path):
    os.makedirs(f'{cache}/gallery', exist_ok=True)
    dst = f'{cache}/gallery/{os.path.basename(path)}'
    if not os.path.exists(dst):
        log('downloading', path)
        subprocess.run(['curl', '-fsSL', '-o', dst + '.part', MAVEN + path], check=True)
        os.rename(dst + '.part', dst)
    return dst


def make_client(pack, d, tc, cache, view, size):
    os.makedirs(f'{d}/bin')
    os.makedirs(f'{d}/natives')
    os.makedirs(f'{d}/launch')
    w, h = size
    open(f'{d}/bin/xrandr', 'w').write(XRANDR.format(w=w, h=h))
    os.chmod(f'{d}/bin/xrandr', 0o755)
    # minecraft.jar: vanilla client + Forge + the pack's client jar mods (the instance's jarmods, in mmc-pack.json
    # order; e0-jarmods ships the current ones), without META-INF
    jars = [f'{cache}/minecraft-1.2.5-client.jar', f'{cache}/forge-1.2.5-3.4.9.171-client.zip']
    inst = zipfile.ZipFile(f'{pack}/EnigmaticaZero-instance.zip')
    import json
    comps = json.loads(inst.read('mmc-pack.json'))['components']
    for c in comps:
        uid = c['uid']
        if uid.startswith('org.multimc.jarmod.'):
            name = uid[len('org.multimc.jarmod.'):] + '.jar'
            if os.path.exists(f'{pack}/e0-jarmods/{name}'):
                jars.append(f'{pack}/e0-jarmods/{name}')
            else:
                inst.extract(f'jarmods/{name}', f'{d}/instjar')
                jars.append(f'{d}/instjar/jarmods/{name}')
    entries = {}
    for j in jars:
        z = zipfile.ZipFile(j)
        for n in z.namelist():
            if not n.startswith('META-INF/') and not n.endswith('/'):
                entries[n] = (z, n)
    with zipfile.ZipFile(f'{d}/minecraft.jar', 'w', zipfile.ZIP_DEFLATED) as out:
        for n, (z, src) in entries.items():
            out.writestr(n, z.read(src))
    shutil.rmtree(f'{d}/instjar', ignore_errors=True)
    cp = [f'{d}/minecraft.jar', f'{tc}/dl/lib/lwjgl-2.9.3.jar', f'{tc}/dl/lib/lwjgl_util-2.9.3.jar']
    for path, native in NATIVES:
        f = fetch(cache, path)
        if native:
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    if n.endswith('.so'):
                        open(f'{d}/natives/{os.path.basename(n)}', 'wb').write(z.read(n))
        else:
            cp.append(f)
    javac = os.environ.get('JAVAC') or find_javac()
    subprocess.run([javac, '-nowarn', '--release', '8', '-d', f'{d}/launch', f'{HERE}/client/E0ClientLaunch.java', f'{HERE}/client/Key.java'],
                   check=True)
    cp.append(f'{d}/launch')
    # game dir: the pack's files (linked, read only) with configs and mods/ entries of its own
    g = f'{d}/home/.minecraft'
    os.makedirs(g)
    skip = {'index.toml', 'pack.toml', 'EnigmaticaZero-instance.zip', 'e0-tools', 'e0-jarmods', 'mods', 'config'}
    for n in os.listdir(pack):
        if n not in skip:
            os.symlink(os.path.abspath(f'{pack}/{n}'), f'{g}/{n}')
    os.makedirs(f'{g}/mods')
    for n in os.listdir(f'{pack}/mods'):
        os.symlink(os.path.abspath(f'{pack}/mods/{n}'), f'{g}/mods/{n}')
    shutil.copytree(f'{pack}/config', f'{g}/config')
    cfg = f'{g}/config/e0.cfg'
    extra = '\ncore.update=false\ncore.update.auto=false\n'
    open(cfg, 'a').write(extra)
    open(f'{g}/options.txt', 'w').write(OPTIONS.format(view=view))
    return cp


# ---------------------------------------------------------------- processes

class Run:
    """Processes this run started (only these are ever stopped) and the test-server lock."""

    def __init__(self):
        self.procs = []
        self.lockfd = None

    def start(self, name, argv, **kw):
        p = subprocess.Popen(argv, **kw)
        self.procs.append((name, p))
        log(f'started {name} (pid {p.pid})')
        return p

    def lock(self, paths):
        if not paths:
            return
        log('waiting for a free test-server slot:', ', '.join(paths))
        while True:
            for path in paths:
                fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    self.lockfd = fd
                    log('holding', path)
                    return
                except BlockingIOError:
                    os.close(fd)
            time.sleep(10)

    def stop(self, server=None):
        for name, p in reversed(self.procs):
            if p.poll() is not None:
                continue
            if p is server and p.stdin:
                try:
                    p.stdin.write(b'stop\n')
                    p.stdin.flush()
                    p.wait(90)
                    log(f'{name} stopped')
                    continue
                except Exception:
                    pass
            p.terminate()
            try:
                p.wait(15)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            log(f'{name} killed')
        self.procs = []
        if self.lockfd is not None:
            os.close(self.lockfd)
            self.lockfd = None


class Server:
    def __init__(self, run, d, java8, xmx):
        self.d = d
        self.n = 0
        self.out = open(f'{d}/console.log', 'wb')
        self.p = run.start('server', [java8, '-Xms256M', f'-Xmx{xmx}', '-jar', 'minecraft_server.jar', 'nogui'], cwd=d,
                           stdin=subprocess.PIPE, stdout=self.out, stderr=subprocess.STDOUT)

    def wait_log(self, pattern, timeout, start=0):
        t = time.time() + timeout
        while time.time() < t:
            if self.p.poll() is not None:
                raise RuntimeError(f'server exited ({self.p.returncode}); see {self.d}/console.log')
            text = open(f'{self.d}/console.log', errors='replace').read()[start:]
            m = re.search(pattern, text)
            if m:
                return m
            time.sleep(1)
        raise TimeoutError(f'no {pattern!r} in the server console after {timeout} s')

    def cmd(self, c, timeout=300):
        self.n += 1
        tag = f'c{self.n}'
        self.p.stdin.write(f'gal {tag} {c}\n'.encode())
        self.p.stdin.flush()
        t = time.time() + timeout
        res = f'{self.d}/gallery.txt'
        while time.time() < t:
            if os.path.exists(res):
                for line in open(res):
                    if line.startswith(tag + ' '):
                        line = line.strip()
                        if ' err ' in line:
                            raise RuntimeError(f'{c}: {line}')
                        return line
            if self.p.poll() is not None:
                raise RuntimeError('server exited')
            time.sleep(0.2)
        raise TimeoutError(c)


def free_display():
    for n in range(90, 200):
        if not os.path.exists(f'/tmp/.X{n}-lock') and not os.path.exists(f'/tmp/.X11-unix/X{n}'):
            return n
    sys.exit('no free X display')


def screenshot(disp, path):
    subprocess.run(['magick', 'import', '-display', f':{disp}', '-window', 'root', path], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def differs(a, b):
    """Fraction of pixels that differ by more than 8% between two screenshots."""
    r = subprocess.run(['magick', 'compare', '-metric', 'AE', '-fuzz', '8%', a, b, 'null:'], capture_output=True, text=True)
    try:
        n = float(r.stderr.split()[0])
    except (IndexError, ValueError):
        return 1.0
    w, h = (int(v) for v in subprocess.run(['magick', 'identify', '-format', '%w %h', a], capture_output=True, text=True).stdout.split())
    return n / (w * h)


# ---------------------------------------------------------------- wiki

def file_name(spec, e):
    name = e.get('file') or f'{spec.get("file_prefix", spec["title"])} - {e["name"]}.png'
    return name.replace(':', '-').replace('/', '-')


def page_path(title):
    t = title.replace(' ', '_').replace('/', '%2F')
    if ':' in t:
        ns, rest = t.split(':', 1)
        return f'{WIKI}/pages/{ns}/{rest.replace(":", "%3A")}.wiki'
    return f'{WIKI}/pages/{t}.wiki'


def gallery_wikitext(spec, entries):
    g = spec.get('gallery', {})
    attrs = ' '.join(f'{k}="{v}"' for k, v in g.items())
    out = [f'<gallery {attrs}>'.replace(' >', '>')]
    for e in entries:
        link = e.get('link')
        name = e['name'] if not link else f'[[{link}]]' if link == e['name'] else f'[[{link}|{e["name"]}]]'
        text = e.get('text', '').strip()
        out.append(f'File:{file_name(spec, e)}|\'\'\'{name}\'\'\'' + (f': {text}' if text else ''))
    out.append('</gallery>')
    return '\n'.join(out)


def write_page(spec, entries):
    path = page_path(spec['title'])
    begin, end = '<!-- generated:gallery begin -->', '<!-- generated:gallery end -->'
    block = f'{begin}\n{gallery_wikitext(spec, entries)}\n{end}'
    if os.path.exists(path):
        text = open(path).read()
        if begin in text and end in text:
            text = text[:text.index(begin)] + block + text[text.index(end) + len(end):]
        else:
            text = text.rstrip() + '\n\n' + block + '\n'
    else:
        cats = ''.join(f'[[Category:{c}]]' for c in spec.get('categories', []))
        text = f'{spec.get("intro", "").strip()}\n\n{block}\n\n{spec.get("outro", "").strip()}\n\n{cats}\n'
        text = re.sub(r'\n{3,}', '\n\n', text).lstrip()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write(text)
    return path


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('spec')
    ap.add_argument('--server-release', required=True, help='server release dir (tools/assemble.py server)')
    ap.add_argument('--client-pack', help='client pack dir (tools/assemble.py client); default: pack-<version>[-test] next to the release')
    ap.add_argument('--port', type=int, default=25668)
    ap.add_argument('--work', help='work dir (deleted afterwards unless --keep); default <workspace>/wt/gallery-<spec>')
    ap.add_argument('--keep', action='store_true', help='keep the work dir (server world, logs, raw screenshots)')
    ap.add_argument('--lock', action='append', default=[], help='test-server slot lock file (repeatable; one free one is held '
                    'with flock while the server runs); also $GALLERY_LOCKS, colon-separated')
    ap.add_argument('--only', help='comma-separated entry ids to (re)shoot; the page still lists every entry')
    ap.add_argument('--xmx', default='2G', help='heap of the server and of the client (default 2G)')
    ap.add_argument('--tc', default=os.environ.get('TC', f'{WS}/tc-mp-port'), help='tc-mp-port checkout (MCP toolchain)')
    ap.add_argument('--cache', default=os.environ.get('E0_CACHE', f'{WS}/sources/cache'))
    ap.add_argument('--no-page', action='store_true', help='only the images')
    ap.add_argument('--page-only', action='store_true', help='only (re)write the page from the spec, no screenshots')
    ap.add_argument('--commit', action='store_true', help='git commit the page and images in the wiki repo')
    ap.add_argument('--push', action='store_true', help='also git pull --rebase and push (implies --commit)')
    a = ap.parse_args()

    spec = load_spec(a.spec)
    entries = spec['entries']
    shoot = [e for e in entries if not a.only or e['id'] in a.only.split(',')]
    anchors = layout(spec)
    stem = os.path.splitext(os.path.basename(a.spec))[0]
    files = []

    if not a.page_only:
        rel = os.path.abspath(a.server_release)
        version = open(f'{rel}/RELEASE').read().strip() if os.path.exists(f'{rel}/RELEASE') else ''
        pack = a.client_pack
        if not pack:
            for c in (f'pack-{version}', f'pack-{version}-test'):
                if os.path.isdir(os.path.join(os.path.dirname(rel), c)):
                    pack = os.path.join(os.path.dirname(rel), c)
                    break
        if not pack or not os.path.isfile(f'{pack}/EnigmaticaZero-instance.zip'):
            sys.exit('no client pack found; pass --client-pack')
        work = os.path.abspath(a.work or f'{WS}/wt/gallery-{stem}')
        if os.path.exists(work):
            sys.exit(f'{work} exists (a previous run kept it?); remove it or pass --work')
        img = spec.get('image', {})
        sw, sh = (int(v) for v in img.get('screen', '1280x720').split('x'))
        crop = img.get('crop', '640x360+320+180')   # the middle of the game window (854x480, centred)
        scale = img.get('size', '640x360')
        java8 = os.environ.get('JAVA8') or find_java8()
        dim = int(spec.get('dimension', 0))
        tod = int(spec.get('time', -1))
        run = Run()
        server = None

        def on_signal(sig, frame):
            raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, on_signal)
        try:
            os.makedirs(f'{work}/shots')
            log('server release', rel, '| client pack', pack, '| work', work)
            build_mod(a.tc, f'{work}/E0Gallery-server.zip', work)
            make_server(rel, f'{work}/server', a.port, spec.get('seed', 'gallery'), f'{work}/E0Gallery-server.zip')
            cp = make_client(pack, f'{work}/client', a.tc, a.cache, int(spec.get('view_distance', 1)), (sw, sh))
            run.lock(a.lock or [p for p in os.environ.get('GALLERY_LOCKS', '').split(':') if p])
            server = Server(run, f'{work}/server', java8, a.xmx)
            server.wait_log(r'Done \(', 600)
            log('server up; building', len(shoot), 'scenes')
            ys = [anchors[e['id']][1] for e in shoot]
            xs = [anchors[e['id']][0] for e in shoot]
            z0 = anchors[shoot[0]['id']][2]
            clear = int(spec.get('clear', 12))
            x0, x1 = min(xs) - clear, max(xs) + clear
            server.cmd(f'load {dim} {x0} {z0 - clear} {x1} {z0 + clear}', 900)
            y0, y1 = max(1, min(ys) - int(spec.get('clear_below', 10))), min(int(spec.get('height', 128)) - 1, max(ys) + int(spec.get('clear_above', 30)))
            server.cmd(f'fill {dim} {x0} {y0} {z0 - clear} {x1} {y1} {z0 + clear} 0', 900)
            if 'biome' in spec:
                server.cmd(f'biome {dim} {x0} {z0 - clear} {x1} {z0 + clear} {int(spec["biome"])}')
            for e in shoot:
                for c in scene_commands(spec, e, anchors[e['id']]):
                    log(e['id'], server.cmd(c, 600))

            disp = free_display()
            xvfb = run.start('Xvfb', ['Xvfb', f':{disp}', '-screen', '0', f'{sw}x{sh}x24', '+extension', 'GLX', '+extension', 'RANDR',
                                      '-nolisten', 'tcp'], stdout=open(f'{work}/xvfb.log', 'wb'), stderr=subprocess.STDOUT)
            time.sleep(3)
            if xvfb.poll() is not None:
                raise RuntimeError(f'Xvfb exited; see {work}/xvfb.log')
            env = dict(os.environ, DISPLAY=f':{disp}', PATH=f'{work}/client/bin:' + os.environ['PATH'])
            g = f'{work}/client/home/.minecraft'
            mark = len(open(f'{work}/server/console.log', errors='replace').read())
            run.start('client', [java8, f'-Xmx{a.xmx}', f'-Djava.library.path={work}/client/natives', f'-Duser.home={work}/client/home',
                                 '-cp', ':'.join(cp), 'E0ClientLaunch', CAMERA, f'127.0.0.1:{a.port}'],
                      cwd=g, env=env, stdout=open(f'{work}/client.log', 'wb'), stderr=subprocess.STDOUT)
            server.wait_log(CAMERA + r' \[.*logged in', 600, mark)
            log('camera player joined')
            time.sleep(int(spec.get('join_wait', 20)))
            # the client opened the game menu (its window had no focus): a click on an empty part of the menu (the
            # window's top left corner) focuses it, Escape closes the menu, E and Escape open and close the inventory
            # (the "press E" hint goes), F1 hides the HUD and the hand
            wx, wy = (sw - 854) // 2, (sh - 480) // 2
            subprocess.run([java8, '-cp', f'{work}/client/launch', 'Key', f'click:{wx + 20},{wy + 20}', 'wait:1500', '27', 'wait:1500', '69',
                            'wait:1500', '27', 'wait:1500', '112', f'move:{wx + 427},{wy + 470}'], env=env, check=True)
            first = True
            for e in shoot:
                ax, ay, az = anchors[e['id']]
                x, y, z, yaw, pitch = camera_pose(e, anchors[e['id']])
                c = clear
                r = server.cmd(f'hold {CAMERA} {dim} {x:.2f} {y:.2f} {z:.2f} {yaw:.1f} {pitch:.1f} {tod} {ax - c} {ay - 10} {az - c} {ax + c} {ay + 30} {az + c}')
                wait = float(e.get('wait', 8)) + (12 if first or f'dimension {dim}' not in r else 0)
                first = False
                time.sleep(wait)
                raw = f'{work}/shots/{e["id"]}.png'
                prev = f'{work}/shots/{e["id"]}.prev.png'
                screenshot(disp, raw)
                for _ in range(int(e.get('settle_tries', 8))):   # until the picture stops changing (chunks still arriving)
                    os.replace(raw, prev)
                    time.sleep(2)
                    screenshot(disp, raw)
                    if differs(prev, raw) < 0.005:
                        break
                os.remove(prev)
                out = f'{WIKI}/files/{file_name(spec, e)}'
                subprocess.run(['magick', raw, '-crop', e.get('crop', crop), '+repage', '-resize', e.get('size', scale), '-strip', out], check=True)
                files.append(out)
                log(e['id'], '->', out)
            server.cmd('release')
        finally:
            run.stop(server.p if server else None)
            if a.keep:
                log('kept', work)
            else:
                shutil.rmtree(work, ignore_errors=True)

    paths = list(files)
    if not a.no_page:
        p = write_page(spec, entries)
        log('page', p)
        paths.append(p)
    if (a.commit or a.push) and paths:
        rels = [os.path.relpath(p, WIKI) for p in paths]
        subprocess.run(['git', '-C', WIKI, 'add', '--'] + rels, check=True)
        if subprocess.run(['git', '-C', WIKI, 'diff', '--cached', '--quiet']).returncode:
            msg = f'{spec["title"]}: gallery from tools/gallery ({stem}, {len(files)} images)'
            subprocess.run(['git', '-C', WIKI, 'commit', '-m', msg, '--'] + rels, check=True)
        if a.push:
            subprocess.run(['git', '-C', WIKI, 'pull', '--rebase'], check=True)
            subprocess.run(['git', '-C', WIKI, 'push'], check=True)


if __name__ == '__main__':
    main()
