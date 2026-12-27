"""Asynchronous variable-frame-rate H.264 recorder for GLFW + PyOpenGL.

Call capture() once per rendered frame, after rendering and before swap_buffers().
OpenGL readback still happens on the game thread, but H.264 encoding and MP4
writing happen on a worker thread so encoding does not stall the game loop.

Install: pip install av numpy PyOpenGL glfw
"""

from fractions import Fraction
from queue import Queue, Full
from threading import Thread, Event
from time import monotonic_ns

import av
import numpy as np
from OpenGL.GL import (
    GL_BACK, GL_PACK_ALIGNMENT, GL_RGB, GL_UNSIGNED_BYTE,
    glReadBuffer, glPixelStorei, glReadPixels,
)


class ScreenRecorder:
    def __init__(self, window, filename="recording.mp4", fps=60, crf=25,
                 queue_size=8):
        import glfw

        self.window = window
        self.filename = filename
        self.fps = fps
        self.crf = crf
        self.queue = Queue(maxsize=queue_size)
        self.closed = False
        self.frames_captured = 0
        self.frames_encoded = 0
        self.frames_dropped = 0
        self.start_ns = None
        self.last_pts = -1
        self.time_base = Fraction(1, 1_000_000)
        self.ready = Event()
        self.worker_error = None

        width, height = glfw.get_framebuffer_size(window)
        if width <= 0 or height <= 0:
            raise RuntimeError("The GLFW window has no drawable framebuffer.")
        self.width = width - width % 2
        self.height = height - height % 2
        if self.width <= 0 or self.height <= 0:
            raise RuntimeError("Framebuffer is too small for H.264 encoding.")

        glPixelStorei(GL_PACK_ALIGNMENT, 1)
        self.worker = Thread(target=self._encode_worker, daemon=True)
        self.worker.start()
        self.ready.wait()
        if self.worker_error:
            raise RuntimeError("Could not start video encoder") from self.worker_error

    def _encode_worker(self):
        container = None
        try:
            container = av.open(self.filename, mode="w")
            stream = container.add_stream("libx264", rate=self.fps)
            stream.width = self.width
            stream.height = self.height
            stream.pix_fmt = "yuv420p"
            stream.time_base = self.time_base
            stream.codec_context.time_base = self.time_base
            stream.options = {
                "preset": "veryfast",
                "tune": "zerolatency",
                "crf": str(self.crf),
            }
            self.ready.set()

            while True:
                item = self.queue.get()
                if item is None:
                    break
                pts, pixels = item
                image = np.frombuffer(pixels, dtype=np.uint8).reshape(
                    self.height, self.width, 3
                )
                frame = av.VideoFrame.from_ndarray(image, format="rgb24")
                frame.pts = pts
                frame.time_base = self.time_base
                for packet in stream.encode(frame):
                    container.mux(packet)
                self.frames_encoded += 1

            for packet in stream.encode(None):
                container.mux(packet)
        except Exception as exc:
            self.worker_error = exc
            self.ready.set()
        finally:
            if container is not None:
                container.close()

    def capture(self):
        """Read one frame and queue it for background encoding."""
        if self.closed:
            return
        if self.worker_error:
            raise RuntimeError("Video encoder failed") from self.worker_error

        import glfw
        width, height = glfw.get_framebuffer_size(self.window)
        if width < self.width or height < self.height:
            return

        now_ns = monotonic_ns()
        if self.start_ns is None:
            self.start_ns = now_ns
        pts = (now_ns - self.start_ns) // 1_000
        if pts <= self.last_pts:
            pts = self.last_pts + 1
        self.last_pts = pts

        glReadBuffer(GL_BACK)
        pixels = glReadPixels(
            0, 0, self.width, self.height, GL_RGB, GL_UNSIGNED_BYTE
        )
        # Flip rows here and copy to immutable bytes before handing off to worker.
        image = np.frombuffer(pixels, dtype=np.uint8).reshape(
            self.height, self.width, 3
        )[::-1]
        data = np.ascontiguousarray(image).tobytes()

        try:
            self.queue.put_nowait((pts, data))
            self.frames_captured += 1
        except Full:
            # Never block gameplay waiting for the encoder. The next frame keeps
            # its real timestamp, so the MP4 does not play faster after a drop.
            self.frames_dropped += 1

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.worker.is_alive():
            self.queue.put(None)
        self.worker.join()
        if self.worker_error:
            raise RuntimeError("Video encoder failed") from self.worker_error

        duration = ((self.last_pts + 1) / 1_000_000) if self.frames_captured else 0
        avg_fps = self.frames_encoded / duration if duration > 0 else 0
        print(
            f"Saved {self.filename}: {self.frames_encoded} encoded frames, "
            f"{self.frames_dropped} dropped, {duration:.2f}s, "
            f"average {avg_fps:.1f} FPS"
        )

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False
