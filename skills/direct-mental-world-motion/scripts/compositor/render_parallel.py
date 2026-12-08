"""Bounded local frame workers with a single parent checkpoint writer.

Every task renders one real global frame with the same Renderer, seeds,
subframe samples, exact fonts and finishing as serial execution. Workers write
only their unique atomic PNG, returning its measured hash and diagnostics.
Only the calling parent may add a frame to a checkpoint or encode a film.
"""
from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
import multiprocessing
from pathlib import Path
import time

from .renderer import Renderer, fingerprint

_renderer = None
_output = None


class ParallelTimeBudgetExpired(RuntimeError):
    """Completed parent-received frames remain valid and resumable."""


def write_rendered_frame(renderer, output, frame):
    # Import late: cli imports this module only after its IO helpers exist.
    from .cli import atomic_frame, frame_name
    image = renderer.render(frame)
    if image.mode != "RGB" or image.size != renderer.size:
        raise ValueError("Renderer returned inconsistent dimensions/mode")
    row = atomic_frame(Path(output) / frame_name(frame), image)
    return {**row, "file": frame_name(frame), "frame": frame,
            "evidence": renderer.frame_evidence}


def _initialize(scene, asset_root, output, scale, subframes, expected_fingerprint):
    global _renderer, _output
    _renderer = Renderer(scene, asset_root, scale=scale, subframes=subframes)
    actual = fingerprint(scene, asset_root, scale, _renderer.subframes)[0]
    if actual != expected_fingerprint:
        raise ValueError("Worker inputs changed before rendering; use a new output")
    _output = Path(output)


def _render_frame(frame):
    if _renderer is None or _output is None:
        raise RuntimeError("Frame worker was not initialized")
    return frame, write_rendered_frame(_renderer, _output, frame)


def render_frames(scene, asset_root, output, frames, *, scale, subframes,
                  workers, expected_fingerprint, deadline=None):
    """Yield completed (global_frame, measured_row) records to the parent.

    At most two tasks per worker are in flight. On a budget stop or error,
    pending tasks are cancelled and running atomic writes finish before return.
    Any PNG not received by the parent is intentionally absent from its
    checkpoint; the ordinary resume verifier will re-render that frame.
    """
    if type(workers) is not int or not 2 <= workers <= 8:
        raise ValueError("Parallel rendering requires 2–8 explicit workers")
    requested_frames = list(frames)
    if any(type(frame) is not int or not 0 <= frame < scene["total_frames"] for frame in requested_frames):
        raise ValueError("Worker frame must be a global integer inside the film")
    if len(set(requested_frames)) != len(requested_frames):
        raise ValueError("A global frame may be assigned to only one worker task")
    if not requested_frames: return
    frames = iter(requested_frames)
    if deadline is not None and time.monotonic() >= deadline:
        raise ParallelTimeBudgetExpired("Time budget exhausted before starting frame workers")
    # Fork avoids importing an interactive <stdin> main on POSIX. Windows
    # uses spawn; the documented CLI and demo entrypoints have main guards.
    method = "fork" if "fork" in multiprocessing.get_all_start_methods() else "spawn"
    pool = ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context(method),
                               initializer=_initialize,
                               initargs=(scene, str(asset_root), str(output), scale, subframes, expected_fingerprint))
    pending = {}; exhausted = False
    def replenish():
        nonlocal exhausted
        while not exhausted and len(pending) < workers * 2:
            try: frame = next(frames)
            except StopIteration:
                exhausted = True; break
            pending[pool.submit(_render_frame, frame)] = frame
    try:
        replenish()
        while pending:
            if deadline is not None and time.monotonic() >= deadline:
                raise ParallelTimeBudgetExpired("Time budget exhausted; resume the parent checkpoint")
            timeout = .25 if deadline is None else max(0, min(.25, deadline - time.monotonic()))
            completed, _ = wait(pending, timeout=timeout, return_when=FIRST_COMPLETED)
            for future in sorted(completed, key=lambda task: pending[task]):
                requested = pending.pop(future)
                try: frame, row = future.result()
                except Exception as exc:
                    raise ValueError(f"Frame {requested} failed in a local worker: {exc}") from exc
                if frame != requested or row.get("frame") != requested:
                    raise ValueError("Worker returned the wrong global frame")
                yield frame, row
            replenish()
    finally:
        for future in pending: future.cancel()
        pool.shutdown(wait=True, cancel_futures=True)
