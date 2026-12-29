#!/usr/bin/env python3
"""EcoPulse - Raspberry Pi 5 program: takes a picture, names the item, answers the main ESP32.

Never run on real hardware. The Raspberry Pi 5 itself is NOT confirmed yet.

  main ESP32 pin 5  -> 1k -> GPIO15 RXD (header pin 10)
  main ESP32 pin 15 <- 1k <- GPIO14 TXD (header pin 8)
  camera board      -> one USB cable (data and power)
  GND is shared through the 12 V to 5.1 V converter. Connect no USB between Pi and main ESP32.

Protocol, the same as ecopulse_camera.ino without a Pi. 115200 baud is ASSUMED:
  "SNAP" -> "PLASTIC,0.93" / "METAL,0.88" / "NONE,0.00"
  "PING" -> "READY", or "NOCAM" when the camera does not answer over USB

THERE IS NO RECOGNITION MODEL YET: classify() always answers NONE, so every item is given back.

Usage: python3 ecopulse_pi.py [--test plastic|metal|none]
"""
import argparse
import time
import zlib

import serial
from serial.tools import list_ports

UART = '/dev/ttyAMA0'       # GPIO14 / GPIO15 on a Pi 5
BAUD = 115200               # ASSUMED: the CAD does not give it
CAMERA_USB_ID = 0x303A      # Espressif native USB. ASSUMED: the native socket is the one used
PHOTO_S = 1.2               # the main ESP32 stops waiting 2 s after SNAP
ANSWER_S = 1.7              # later than this the answer is NONE: an old answer must never sort an item
PING_S = 0.5
MAX_JPEG = 2_000_000


def classify(jpeg):
    """Put the trained model here. Returns ('PLASTIC' | 'METAL' | 'NONE', confidence 0 to 1).

    It has about 0.5 s, and must be loaded before the main loop starts.
    """
    return 'NONE', 0.0


class Camera:
    """The ESP32-S3-CAM on USB. Any cable problem closes the port; the next call opens it again."""

    def __init__(self, port=None):
        self.fixed_port, self.usb = port, None

    def _open(self):
        if self.usb:
            return
        port = self.fixed_port or next((p.device for p in list_ports.comports() if p.vid == CAMERA_USB_ID), None)
        if not port:
            raise OSError('camera not found on USB')
        self.usb = serial.Serial(port, BAUD, timeout=0.05, write_timeout=0.5)

    def _close(self):
        if self.usb:
            self.usb.close()
        self.usb = None

    def _line(self, deadline):
        line = b''
        while time.monotonic() < deadline:
            c = self.usb.read(1)
            if c == b'\n':
                return line.decode('ascii', 'replace').strip()
            line = (line + c)[-200:]
        raise TimeoutError('camera did not answer')

    def _ask(self, word, starts, deadline):
        """Sends a word and returns the first line that answers it. Log lines are skipped."""
        self._open()
        self.usb.reset_input_buffer()
        self.usb.write(b'\n' + word + b'\n')
        while True:
            line = self._line(deadline)
            if line.startswith(starts):
                return line

    def ready(self):
        try:
            return self._ask(b'PING', ('READY', 'NOCAM'), time.monotonic() + PING_S) == 'READY'
        except (OSError, TimeoutError) as e:
            print('Camera:', e, flush=True)
            self._close()
            return False

    def photo(self, deadline):
        """Returns the JPEG bytes, or None."""
        try:
            line = self._ask(b'PHOTO', ('JPG ', 'NOPHOTO'), deadline)
            if line == 'NOPHOTO':
                print('Camera: no photo, check the ribbon', flush=True)
                return None
            _, size, crc = line.split()
            size, crc = int(size), int(crc, 16)
            if not 0 < size <= MAX_JPEG:
                raise ValueError(f'bad picture size {size}')
            data = bytearray()
            while len(data) < size:
                if time.monotonic() > deadline:
                    raise TimeoutError(f'picture stopped at {len(data)} of {size} bytes')
                data += self.usb.read(min(size - len(data), 65536))
            if zlib.crc32(data) != crc:
                raise ValueError('picture damaged on the way')
            return bytes(data)
        except (OSError, TimeoutError, ValueError) as e:
            print('Camera:', e, flush=True)
            self._close()
            return None


def answer_snap(camera, test=None):
    start = time.monotonic()
    if test:
        print('TEST ANSWER, not recognition', flush=True)
        return f'{test},{0 if test == "NONE" else 0.99:.2f}'
    name, confidence = 'NONE', 0.0
    jpeg = camera.photo(start + PHOTO_S)
    if jpeg:
        try:
            name, confidence = classify(jpeg)
        except Exception as e:      # a broken model must give the item back, not stop the machine
            print('Model error:', repr(e), flush=True)
            name, confidence = 'NONE', 0.0
    if time.monotonic() - start > ANSWER_S:
        print('Too slow: answering NONE', flush=True)
        name, confidence = 'NONE', 0.0
    return f'{name},{confidence:.2f}'


def serve(link, camera, test=None):
    line = b''
    while True:
        c = link.read(1)
        if not c:
            continue
        if c != b'\n':
            line = (line + c)[-20:]
            continue
        word, line = line.strip(), b''
        # endswith: the first bytes after power-up can be noise
        if word.endswith(b'SNAP'):
            reply = answer_snap(camera, test)
        elif word.endswith(b'PING'):
            reply = 'READY' if camera.ready() else 'NOCAM'
        else:
            continue
        link.write(reply.encode() + b'\n')
        print(word.decode('ascii', 'replace'), '->', reply, flush=True)


def main():
    a = argparse.ArgumentParser(description='EcoPulse camera and recognition on the Raspberry Pi')
    a.add_argument('--test', choices=['plastic', 'metal', 'none'], help='TEST ONLY: the same answer for every item')
    a.add_argument('--uart', default=UART)
    a.add_argument('--camera', help='camera port, found by itself when left out')
    o = a.parse_args()
    camera = Camera(o.camera)
    with serial.Serial(o.uart, BAUD, timeout=0.2) as link:
        link.reset_input_buffer()
        print('EcoPulse Pi. Camera:', 'ok' if camera.ready() else 'NOT WORKING', '| no model yet: always NONE', flush=True)
        serve(link, camera, o.test and o.test.upper())


if __name__ == '__main__':
    main()
