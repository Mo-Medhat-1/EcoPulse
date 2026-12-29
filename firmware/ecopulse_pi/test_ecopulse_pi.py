#!/usr/bin/env python3
"""Checks ecopulse_pi.py with a pretend camera and a pretend main ESP32 (Linux, needs pyserial).

Usage: python3 test_ecopulse_pi.py        No hardware is used, so this proves the protocol only.
"""
import os
import threading
import time
import tty
import unittest
import zlib
from unittest import mock

import serial

import ecopulse_pi as pi

JPEG = b'\xff\xd8' + bytes(range(256)) * 200 + b'\nREADY\nJPG 1 0\n\xff\xd9'   # looks like protocol lines on purpose


def pty_pair():
    a, b = os.openpty()
    tty.setraw(a), tty.setraw(b)
    return a, os.ttyname(b)


class Case(unittest.TestCase):
    def setUp(self):
        self.mode = 'ok'
        self.cam, cam_port = pty_pair()
        self.esp, esp_port = pty_pair()
        threading.Thread(target=self.fake_camera, daemon=True).start()
        self.camera = pi.Camera(cam_port)
        self.link = serial.Serial(esp_port, 115200, timeout=0.2)
        self.test = None
        mock.patch('builtins.print').start()
        self.addCleanup(mock.patch.stopall)

    def start(self):
        threading.Thread(target=pi.serve, args=(self.link, self.camera, self.test), daemon=True).start()

    def fake_camera(self):
        line = b''
        while True:
            c = os.read(self.cam, 1)
            if c != b'\n':
                line += c
                continue
            word, line = line, b''
            if self.mode == 'silent' or not word:
                continue
            if word == b'PING':
                os.write(self.cam, b'some log line\n' + (b'NOCAM\n' if self.mode == 'nocam' else b'READY\n'))
            elif word == b'PHOTO' and self.mode == 'nocam':
                os.write(self.cam, b'NOPHOTO\n')
            elif word == b'PHOTO':
                body = JPEG[:len(JPEG) // 2] if self.mode == 'cut' else JPEG
                crc = zlib.crc32(JPEG) ^ (self.mode == 'damaged')
                data = b'some log line\nJPG %d %08x\n' % (len(JPEG), crc) + body
                while data:
                    data = data[os.write(self.cam, data[:1000]):]

    def ask(self, word):
        """What the main ESP32 does: send a word, wait 2 s for one line."""
        t0, line = time.monotonic(), b''
        os.write(self.esp, word + b'\n')
        os.set_blocking(self.esp, False)
        while not line.endswith(b'\n'):
            self.assertLess(time.monotonic() - t0, 2.0, 'no answer in 2 s')
            try:
                line += os.read(self.esp, 100)
            except BlockingIOError:
                time.sleep(0.005)
        return line.decode().strip()

    def test_no_model_gives_none(self):
        self.start()
        self.assertEqual(self.ask(b'\nPING'), 'READY')
        self.assertEqual(self.ask(b'SNAP'), 'NONE,0.00')

    def test_picture_reaches_the_model(self):
        with mock.patch.object(pi, 'classify', side_effect=lambda j: ('PLASTIC', 0.93) if j == JPEG else ('NONE', 0)):
            self.start()
            self.assertEqual(self.ask(b'\xf0\x81SNAP'), 'PLASTIC,0.93')     # noise first
            self.assertEqual(self.ask(b'SNAP'), 'PLASTIC,0.93')

    def test_camera_problems_give_none_in_time(self):
        with mock.patch.object(pi, 'classify', return_value=('METAL', 0.99)):
            self.start()
            for self.mode in ('silent', 'nocam', 'cut', 'damaged'):
                with self.subTest(self.mode):
                    self.assertEqual(self.ask(b'SNAP'), 'NONE,0.00')
            self.mode = 'ok'
            time.sleep(0.1)
            self.assertEqual(self.ask(b'SNAP'), 'METAL,0.99')               # works again by itself

    def test_ping_without_camera(self):
        self.start()
        for self.mode in ('silent', 'nocam'):
            self.assertEqual(self.ask(b'PING'), 'NOCAM')

    def test_unplugged_usb(self):
        self.camera = pi.Camera('/dev/does-not-exist')
        self.start()
        self.assertEqual(self.ask(b'PING'), 'NOCAM')
        self.assertEqual(self.ask(b'SNAP'), 'NONE,0.00')

    def test_slow_or_broken_model_gives_none(self):
        self.start()
        with mock.patch.object(pi, 'classify', side_effect=lambda j: time.sleep(1.75) or ('METAL', 0.99)):
            self.assertEqual(self.ask(b'SNAP'), 'NONE,0.00')
        with mock.patch.object(pi, 'classify', side_effect=RuntimeError('broken')):
            self.assertEqual(self.ask(b'SNAP'), 'NONE,0.00')

    def test_test_answer(self):
        self.test = 'METAL'
        self.start()
        self.assertEqual(self.ask(b'SNAP'), 'METAL,0.99')


if __name__ == '__main__':
    unittest.main()
