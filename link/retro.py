#!/usr/bin/env python3
# Web PocketStation - Copyright (C) 2026 the Web PocketStation authors.
# Free software under the GNU General Public License, version 3 or later; see LICENSE. No warranty.
"""A small libretro front-end for PCSX-ReARMed with an emulated PocketStation in memory card slot 1.

There is no window and no sound: frames go to memory and are saved as PNG files on request.
It is meant for scripts and tests, not for playing.

    from retro import Retro, PocketStation
    pk = PocketStation(bios='J110.bin', card='card.mcd')
    r = Retro(core='pcsx_rearmed_libretro.so', disc='game.cue', system_dir='system', pocketstation=pk)
    r.run(600)                        # frames
    r.tap('circle'); r.shot('ps1.png')
    pk.shot('pocketstation.png')
    open('card-after.mcd', 'wb').write(pk.card())

The core must be built with pcsx_rearmed-sio-ext-hook.patch (see README.md in this folder).
Without `pocketstation`, any libretro PCSX-ReARMed core works and slot 1 holds a plain card.

Pad names: cross circle square triangle start select up down left right l1 r1 l2 r2
"""
import ctypes as C, os, shutil, struct, subprocess, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))

PAD = dict(cross=0, square=1, select=2, start=3, up=4, down=5, left=6, right=7,
           circle=8, triangle=9, l1=10, r1=11, l2=12, r2=13)


class GameInfo(C.Structure):
    _fields_ = [('path', C.c_char_p), ('data', C.c_void_p), ('size', C.c_size_t), ('meta', C.c_char_p)]


class DiskControl(C.Structure):
    """retro_disk_control_callback (RETRO_ENVIRONMENT_SET_DISK_CONTROL_INTERFACE = 13)."""
    _fields_ = [('set_eject_state', C.CFUNCTYPE(C.c_bool, C.c_bool)),
                ('get_eject_state', C.CFUNCTYPE(C.c_bool)),
                ('get_image_index', C.CFUNCTYPE(C.c_uint)),
                ('set_image_index', C.CFUNCTYPE(C.c_bool, C.c_uint)),
                ('get_num_images', C.CFUNCTYPE(C.c_uint)),
                ('replace_image_index', C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)),
                ('add_image_index', C.CFUNCTYPE(C.c_bool))]


class Variable(C.Structure):
    _fields_ = [('key', C.c_char_p), ('value', C.c_char_p)]


ENV = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
VIDEO = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
ASAMPLE = C.CFUNCTYPE(None, C.c_int16, C.c_int16)
ABATCH = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
POLL = C.CFUNCTYPE(None)
STATE = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)
SIOHOOK = C.CFUNCTYPE(C.c_int, C.c_int, C.c_int, C.c_int)


class PocketStation:
    """The PocketStation emulator (pkbridge.mjs, run with Node), docked.

    bios: your own PocketStation BIOS dump. card: a memory card image, or None for a blank card.
    node: the Node program to use (default: the NODE environment variable, then `node`).
    date: an ISO date and time such as '2026-11-03T15:00' to pin the clock, for repeatable runs.
    """

    def __init__(self, bios, card=None, node=None, date=None):
        node = node or os.environ.get('NODE') or shutil.which('node')
        if not node:
            raise RuntimeError('Node.js not found: install it, or pass node= or set NODE')
        env = dict(os.environ)
        if date:
            env['PKDATE'] = date
        cmd = [node, os.path.join(HERE, 'pkbridge.mjs'), bios] + ([card] if card else [])
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0, env=env)
        self.log = None     # set to a list to record (byte sent, reply, ack) for every transfer byte
        self.transfers = 0  # card transfers finished so far
        self.busy = False   # a card transfer happened since /SEL went low

    def _req(self, data, n):
        self.p.stdin.write(data)
        out = b''
        while len(out) < n:
            part = self.p.stdout.read(n - len(out))
            if not part:
                raise RuntimeError('pkbridge.mjs stopped (wrong BIOS or card path?)')
            out += part
        return out

    def hook(self, port, byte, first):
        """The function PCSX-ReARMed calls for every memory card byte (see the patch)."""
        if first < 0:
            if self.busy:   # /SEL is also released after every joypad poll; only card transfers matter
                self.busy = False
                self.transfers += 1
                self._req(b'E', 1)
                if self.log is not None: self.log.append(None)
            return 0
        self.busy = True
        r, ack = self._req(bytes((ord('B'), byte, first)), 2)
        if self.log is not None: self.log.append((byte, r, ack))
        return r | (ack << 8)

    def transfer(self, data):
        """Send one whole transfer the way a PlayStation would; returns [(reply, ack)] per byte.
        Stops early when the PocketStation does not acknowledge a byte."""
        out = []
        for i, b in enumerate(data):
            r = self.hook(0, b, 1 if i == 0 else 0)
            out.append((r & 0xFF, r >> 8))
            if not r >> 8:
                break
        self.hook(0, 0, -1)
        self.advance(0.002)   # a PlayStation leaves a gap here; the BIOS uses it to finish a write
        return out

    def advance(self, seconds):
        self._req(b'T' + struct.pack('<I', int(seconds * 1e6)), 1)

    def buttons(self, mask):
        """Held buttons: 1 action, 2 right, 4 left, 8 down, 16 up."""
        self._req(bytes((ord('P'), mask)), 1)

    def dock(self, on):
        self._req(bytes((ord('D'), 1 if on else 0)), 1)

    def frame(self):
        """The 32x32 LCD as 1024 bytes, 1 = dark pixel."""
        return self._req(b'F', 1024)

    def shot(self, path, scale=4):
        f = self.frame()
        w = 32 * scale
        rgb = bytearray()
        for y in range(w):
            for x in range(w):
                rgb += b'\x20\x28\x20' if f[(y // scale) * 32 + x // scale] else b'\xb8\xc8\xb0'
        write_png(path, w, w, bytes(rgb))

    def card(self):
        """The memory card contents (128 KB) as they are now."""
        return self._req(b'C', 0x20000)

    def ram(self):
        return self._req(b'M', 2048)

    def save(self, path):
        b = os.path.abspath(path).encode()
        self._req(b'S' + struct.pack('<H', len(b)) + b, 1)

    def load(self, path):
        b = os.path.abspath(path).encode()
        self._req(b'L' + struct.pack('<H', len(b)) + b, 1)

    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            self.p.wait(timeout=5)


class Retro:
    """PCSX-ReARMed (libretro) running one disc.

    core: path to pcsx_rearmed_libretro.so. disc: a .cue (or other image the core accepts).
    system_dir: folder the core uses as its system and save folder; put your own PlayStation BIOS
    there if you want the real one (the core falls back to its built-in replacement).
    options: extra core options, e.g. {'pcsx_rearmed_drc': 'disabled'}.
    pocketstation: a PocketStation object to put in memory card slot 1.
    """

    def __init__(self, core, disc, system_dir, options=None, pocketstation=None):
        os.makedirs(system_dir, exist_ok=True)
        self.opts = {b'pcsx_rearmed_bios': b'auto', b'pcsx_rearmed_drc': b'enabled',
                     b'pcsx_rearmed_memcard1': b'libretro', b'pcsx_rearmed_memcard2': b'disabled'}
        self.opts.update({k.encode(): v.encode() for k, v in (options or {}).items()})
        self._keep = []
        self.buttons = 0
        self.frame = None
        self.fmt = 0
        self.disk = None
        self.lib = C.CDLL(os.path.abspath(core))
        self._sysdir = C.c_char_p(os.path.abspath(system_dir).encode())
        cb = [ENV(self._env), VIDEO(self._video), ASAMPLE(lambda l, r: None),
              ABATCH(lambda d, n: n), POLL(lambda: None), STATE(self._state)]
        self._cb = cb
        self.lib.retro_set_environment(cb[0])
        self.lib.retro_init()
        for name, f in zip(('video_refresh', 'audio_sample', 'audio_sample_batch', 'input_poll', 'input_state'), cb[1:]):
            getattr(self.lib, 'retro_set_' + name)(f)
        self.pk = pocketstation
        if self.pk:
            try:
                hooks = (SIOHOOK * 2).in_dll(self.lib, 'retro_sio_ext_hook')
            except ValueError:
                raise RuntimeError('this core has no retro_sio_ext_hook: build it with '
                                   'pcsx_rearmed-sio-ext-hook.patch (see link/README.md)') from None
            self._hook = SIOHOOK(self.pk.hook)
            hooks[0] = self._hook    # slot 1; the built-in card there is no longer asked
        gi = GameInfo(os.path.abspath(disc).encode(), None, 0, None)
        assert self.lib.retro_load_game(C.byref(gi)), 'load_game failed'
        self.lib.retro_get_memory_data.restype = C.c_void_p
        self.lib.retro_get_memory_size.restype = C.c_size_t
        self.lib.retro_serialize_size.restype = C.c_size_t

    # --- callbacks from the core
    def _env(self, cmd, data):
        cmd &= 0xFFFF
        if cmd == 9 or cmd == 31:                       # system / save directory
            C.cast(data, C.POINTER(C.c_char_p))[0] = self._sysdir
            return True
        if cmd == 10:                                    # pixel format
            self.fmt = C.cast(data, C.POINTER(C.c_int))[0]
            return True
        if cmd == 15:                                    # get variable
            v = C.cast(data, C.POINTER(Variable))[0]
            val = self.opts.get(v.key)
            if val is None:
                return False
            s = C.c_char_p(val); self._keep.append(s)
            C.cast(data, C.POINTER(Variable))[0].value = val
            return True
        if cmd == 3:                                     # can dupe
            C.cast(data, C.POINTER(C.c_bool))[0] = True
            return True
        if cmd == 13:                                    # disk control interface (disc swap)
            self.disk = C.cast(data, C.POINTER(DiskControl))[0]
            return True
        if cmd == 17:                                    # variables updated?
            C.cast(data, C.POINTER(C.c_bool))[0] = False
            return True
        return False

    def _video(self, data, w, h, pitch):
        if data:
            self.frame = (C.string_at(data, pitch * h), w, h, pitch)

    def _state(self, port, dev, idx, bid):
        if port == 0 and dev == 1:
            return 1 if self.buttons & (1 << bid) else 0
        return 0

    # --- driving
    def run(self, frames=1):
        for _ in range(frames):
            self.lib.retro_run()
            if self.pk:
                self.pk.advance(1 / 60)   # the PocketStation's clock follows the PlayStation's frames

    def hold(self, *names, frames=4):
        self.buttons = sum(1 << PAD[n] for n in names)
        self.run(frames)
        self.buttons = 0

    def tap(self, *names, frames=4, after=20):
        self.hold(*names, frames=frames)
        self.run(after)

    def swap(self, disc):
        """Open the lid, put in another disc, close the lid."""
        d = self.disk
        assert d, 'core gave no disk control interface'
        d.set_eject_state(True); self.run(180)
        n = d.get_num_images()
        d.add_image_index()
        gi = GameInfo(os.path.abspath(disc).encode(), None, 0, None)
        self._keep.append(gi)
        assert d.replace_image_index(n, C.cast(C.byref(gi), C.c_void_p))
        d.set_image_index(n); self.run(180)
        d.set_eject_state(False)
        time.sleep(2.5)    # the core closes the lid 2 wall-clock seconds later
        self.run(60)

    def ram(self):
        """The PlayStation's 2 MB of main RAM."""
        p = self.lib.retro_get_memory_data(2)
        return C.string_at(p, self.lib.retro_get_memory_size(2))

    def card(self):
        """The core's own slot 1 card (not used while a PocketStation is docked there)."""
        p = self.lib.retro_get_memory_data(0)
        return C.string_at(p, self.lib.retro_get_memory_size(0)) if p else None

    def set_card(self, data):
        p = self.lib.retro_get_memory_data(0)
        C.memmove(p, data, len(data))

    def save(self, path):
        """Save state. The PocketStation's state goes next to it as path + '.pk'."""
        n = self.lib.retro_serialize_size()
        buf = C.create_string_buffer(n)
        assert self.lib.retro_serialize(buf, C.c_size_t(n))
        open(path, 'wb').write(buf.raw)
        if self.pk:
            self.pk.save(path + '.pk')

    def load(self, path):
        b = open(path, 'rb').read()
        assert self.lib.retro_unserialize(b, C.c_size_t(len(b)))
        if self.pk and os.path.exists(path + '.pk'):
            self.pk.load(path + '.pk')

    def rgb(self):
        data, w, h, pitch = self.frame
        out = bytearray()
        for y in range(h):
            row = data[y * pitch:y * pitch + (w * (4 if self.fmt == 1 else 2))]
            if self.fmt == 1:           # XRGB8888
                for x in range(w):
                    b, g, r = row[x * 4], row[x * 4 + 1], row[x * 4 + 2]
                    out += bytes((r, g, b))
            else:
                for x in range(w):
                    v = row[x * 2] | row[x * 2 + 1] << 8
                    if self.fmt == 2:   # RGB565
                        out += bytes(((v >> 11) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3))
                    else:               # 0RGB1555
                        out += bytes((((v >> 10) & 31) << 3, ((v >> 5) & 31) << 3, (v & 31) << 3))
        return bytes(out), w, h

    def shot(self, path):
        pix, w, h = self.rgb()
        write_png(path, w, h, pix)


def write_png(path, w, h, rgb):
    raw = b''.join(b'\0' + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))
