"""Incremental 30-minute thermal history graph shared by canvas themes."""

from __future__ import annotations

import time
from collections import deque
from typing import Callable, Deque, List, Optional, Tuple

from ...ui.draw import fill, line

Snapshot = Tuple[float, float, Optional[float]]
Point = Optional[Tuple[int, int]]


class ThermalGraph:
    def __init__(
        self,
        panel,
        snapshot: Callable[[], Snapshot],
        rect: Tuple[int, int, int, int],
        colors: Tuple[int, ...],
        bg: int,
        grid: int,
        *,
        max_temp: float = 300.0,
        sample_interval: float = 0.9,
        minute_seconds: float = 60.0,
        window_seconds: float = 30 * 60.0,
    ) -> None:
        self.panel = panel
        self.snapshot = snapshot
        self.x, self.y, self.w, self.h = rect
        self.colors = tuple(colors)
        self.bg = bg
        self.grid = grid
        self.max_temp = max_temp
        self.sample_interval = sample_interval
        self.minute_seconds = minute_seconds
        self.window_seconds = window_seconds
        self.history: Deque[Tuple[float, float, float, Optional[float]]] = deque()
        self.last_sample = 0.0
        self.minute_base = 0.0
        self.drawn_minute_base = 0.0
        self.last_plotted_ts = 0.0
        self.gap_prev: List[Point] = [None] * len(self.colors)
        self.needs_full = True
        self.gap_w = max(1, int(round(self.w / 30.0)))
        self.left_w = self.w - self.gap_w
        self.gap_x = self.x + self.left_w
        self.redraw_points = max(2, self.left_w // 2 + 1)

    def reset_view(self) -> None:
        self.drawn_minute_base = 0.0
        self.last_plotted_ts = 0.0
        self.gap_prev = [None] * len(self.colors)
        self.needs_full = True

    def record_sample(self, now: Optional[float] = None) -> bool:
        if now is None:
            now = time.monotonic()
        snapshot = self.snapshot()
        if self.minute_base <= 0.0:
            self.minute_base = now
        elif now - self.minute_base >= self.minute_seconds:
            minutes = int((now - self.minute_base) // self.minute_seconds)
            self.minute_base += minutes * self.minute_seconds
        if not self.history or now - self.history[-1][0] > self.window_seconds:
            self.history.clear()
            for index in range(174, -1, -1):
                self.history.append((now - index * 10.0, snapshot[0], snapshot[1], snapshot[2]))
        if self.last_sample <= 0.0 or now - self.last_sample >= self.sample_interval:
            self.history.append((now, snapshot[0], snapshot[1], snapshot[2]))
            self.last_sample = now
            while len(self.history) > 1 and self.history[0][0] < now - self.window_seconds - 30.0:
                self.history.popleft()
            return True
        return False

    def sync(self) -> None:
        self.record_sample()
        if self.minute_base <= 0.0:
            return
        if self.needs_full or self.drawn_minute_base != self.minute_base:
            self._redraw_history(self.minute_base)
            self.gap_prev = [None] * len(self.colors)
            self.drawn_minute_base = self.minute_base
            self.last_plotted_ts = self.minute_base - 1e-9
            self.needs_full = False
        pending = []
        for sample in reversed(self.history):
            if sample[0] <= self.last_plotted_ts:
                break
            pending.append(sample)
        for sample in reversed(pending):
            self._plot_gap_sample(sample[0], (sample[1], sample[2], sample[3]))
            self.last_plotted_ts = sample[0]

    def _graph_y(self, value: float) -> int:
        clamped = max(0.0, min(self.max_temp, value))
        return self.y + (self.h - 1) - int(round(clamped * (self.h - 1) / self.max_temp))

    def _draw_grid(self) -> None:
        for index in (1, 2):
            gy = self.y + int(round((self.h - 1) * index / 3))
            line(
                self.panel,
                self.x,
                gy,
                self.x + self.w - 1,
                gy,
                self.grid,
            )
        for index in (1, 2):
            gx = self.x + int(round((self.w - 1) * index / 3))
            line(
                self.panel,
                gx,
                self.y,
                gx,
                self.y + self.h - 1,
                self.grid,
            )

    def _draw_series(self, points: List[Point], color: int) -> None:
        run_start: Optional[Tuple[int, int]] = None
        last: Optional[Tuple[int, int]] = None
        last_y: Optional[int] = None
        for point in points:
            if point is None:
                run_start = None
                last = None
                last_y = None
                continue
            if run_start is None or last is None or last_y is None:
                run_start = point
                last = point
                last_y = point[1]
                continue
            if point[1] == last_y:
                last = point
                continue
            if last != run_start:
                line(
                    self.panel,
                    run_start[0],
                    run_start[1],
                    last[0],
                    last[1],
                    color,
                )
            line(self.panel, last[0], last[1], point[0], point[1], color)
            run_start = point
            last = point
            last_y = point[1]
        if run_start is not None and last is not None and last != run_start:
            line(
                self.panel,
                run_start[0],
                run_start[1],
                last[0],
                last[1],
                color,
            )

    def _redraw_history(self, base_time: float) -> None:
        fill(self.panel, self.x, self.y, self.w, self.h, self.bg)
        self._draw_grid()
        samples = list(self.history)
        if not samples:
            return
        start = base_time - 29 * self.minute_seconds
        span = 29 * self.minute_seconds
        series: List[List[Point]] = [[] for _ in self.colors]
        sample_index = 0
        for index in range(self.redraw_points):
            target = start + span * index / (self.redraw_points - 1)
            while sample_index + 1 < len(samples) and abs(
                samples[sample_index + 1][0] - target
            ) <= abs(samples[sample_index][0] - target):
                sample_index += 1
            sample = samples[sample_index]
            x = self.x + int(round(index * (self.left_w - 1) / (self.redraw_points - 1)))
            for channel in range(len(self.colors)):
                value = sample[channel + 1]
                if value is None:
                    series[channel].append(None)
                else:
                    series[channel].append((x, self._graph_y(value)))
        for channel, color in enumerate(self.colors):
            self._draw_series(series[channel], color)

    def _plot_gap_sample(self, now: float, snapshot: Snapshot) -> None:
        elapsed = max(0.0, min(self.minute_seconds, now - self.minute_base))
        x = self.gap_x + min(
            self.gap_w - 1,
            int(elapsed * self.gap_w / self.minute_seconds),
        )
        for channel, color in enumerate(self.colors):
            value = snapshot[channel]
            if value is None:
                self.gap_prev[channel] = None
                continue
            y = self._graph_y(value)
            previous = self.gap_prev[channel]
            if previous is None:
                fill(self.panel, x, y, 1, 1, color)
            elif previous != (x, y):
                line(self.panel, previous[0], previous[1], x, y, color)
            self.gap_prev[channel] = (x, y)
