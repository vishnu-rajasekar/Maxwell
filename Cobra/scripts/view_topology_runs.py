"""
Interactive compas_viewer for topology "runs" recorded by
record_topology_runs.py. Left/Right arrow keys switch between runs
(generations); Up/Down arrow keys step through the rule-application trace
within the current run (seed -> after edit 1 -> after edit 2 -> ...).

Ported from Bonobo's KernelRunViewer
(bonobo/scripts/view_vector_gs_kernel_run.py), same key-navigation
mechanism (monkey-patching renderer.keyPressEvent), adapted from a
truss/graph payload (nodes+members) to a quad-mesh topology payload (V+F).

Run: python scripts/view_topology_runs.py
"""
import json
import sys
from pathlib import Path

from compas.colors import Color
from compas.datastructures import Mesh

try:
    from PySide6.QtCore import Qt
except Exception:  # pragma: no cover - environment dependent
    Qt = None
try:
    from PySide6.QtGui import QAction
except Exception:  # pragma: no cover - environment dependent
    QAction = None
try:
    from PySide6.QtWidgets import QLabel
except Exception:  # pragma: no cover - environment dependent
    QLabel = None

try:
    from compas_viewer import Viewer
except Exception as error:  # pragma: no cover - environment dependent
    Viewer = None
    VIEWER_IMPORT_ERROR = error
else:
    VIEWER_IMPORT_ERROR = None


RUNS_DIR = Path(__file__).parent.parent / "runs" / "topology"
TARGET_COLOR = Color.red()
DEFAULT_VERTEX_COLOR = Color(0.15, 0.15, 0.15)
DEFAULT_FACE_COLOR = Color(0.68, 0.85, 0.9)


def _load_runs(runs_dir: Path) -> list[dict]:
    payloads = []
    for run_dir in sorted(runs_dir.iterdir()):
        run_file = run_dir / "topology_run.json"
        if run_file.exists():
            with open(run_file) as f:
                payloads.append(json.load(f))
    if not payloads:
        raise FileNotFoundError(
            f"No topology_run.json files under {runs_dir}. "
            "Run scripts/record_topology_runs.py first."
        )
    return payloads


def _validity(topology: dict) -> dict:
    """Same invariant tests/test_pipeline_smoke.py's _assert_valid_quad_mesh
    checks, as an on-screen signal instead of an assertion: every face has 4
    distinct vertex indices, and every vertex is referenced by some face."""
    V, F = topology["V"], topology["F"]
    all_quads = all(len(set(f)) == 4 for f in F)
    referenced = {v for f in F for v in f}
    orphans = sorted(set(range(len(V))) - referenced)
    return {"valid_quad_mesh": all_quads and not orphans, "orphans": orphans}


class TopologyRunViewer:
    def __init__(self, viewer, runs: list[dict]):
        self.viewer = viewer
        self.runs = runs
        self.current_index = 0
        self.current_step_index = None  # None = latest/final
        self._statusbar = None
        self._info_overlay = None

    def init_controls(self):
        self._statusbar = self.viewer.ui.statusbar.widget
        if QLabel is not None:
            self._info_overlay = QLabel(self.viewer.renderer)
            self._info_overlay.move(12, 12)
            self._info_overlay.setStyleSheet(
                "background-color: rgba(255, 255, 255, 220); color: #222; "
                "padding: 8px; border: 1px solid #bbb; font-family: monospace;"
            )
        self._add_toolbar_action("Prev Run", "View previous generation", self.show_previous_run)
        self._add_toolbar_action("Next Run", "View next generation", self.show_next_run)
        self._add_toolbar_action("Prev Step", "View previous rule application", self.show_previous_step)
        self._add_toolbar_action("Next Step", "View next rule application", self.show_next_step)
        self._install_key_navigation()

    def _add_toolbar_action(self, text, tooltip, action):
        # Not viewer.ui.toolbar.add_action(): in the installed compas_viewer
        # 2.0.2 + PySide6 6.11.1 combination it raises TypeError internally
        # (QToolBar.addWidget(Button) -- Button isn't a valid QWidget for
        # this PySide6 version). Manual QAction via .widget, same as
        # Bonobo's KernelRunViewer, avoids that broken code path.
        toolbar = self.viewer.ui.toolbar.widget
        if QAction is None:
            return None
        qaction = QAction(text, toolbar)
        qaction.setToolTip(tooltip)
        qaction.triggered.connect(action)
        toolbar.addAction(qaction)
        return qaction

    def _install_key_navigation(self):
        if Qt is None:
            return
        renderer = self.viewer.renderer
        original = renderer.keyPressEvent
        browser = self

        def keypress(event):
            if event.key() == Qt.Key_Left:
                browser.show_previous_run()
                event.accept()
                return
            if event.key() == Qt.Key_Right:
                browser.show_next_run()
                event.accept()
                return
            if event.key() == Qt.Key_Up:
                browser.show_previous_step()
                event.accept()
                return
            if event.key() == Qt.Key_Down:
                browser.show_next_step()
                event.accept()
                return
            original(event)

        renderer.keyPressEvent = keypress

    def show_previous_run(self):
        self.current_index = (self.current_index - 1) % len(self.runs)
        self.current_step_index = None
        self.render_current()

    def show_next_run(self):
        self.current_index = (self.current_index + 1) % len(self.runs)
        self.current_step_index = None
        self.render_current()

    def show_previous_step(self):
        trace = self.runs[self.current_index]["trace"]
        final_index = len(trace)
        current = final_index if self.current_step_index is None else self.current_step_index
        self.current_step_index = max(0, current - 1)
        self.render_current()

    def show_next_step(self):
        trace = self.runs[self.current_index]["trace"]
        final_index = len(trace)
        current = final_index if self.current_step_index is None else self.current_step_index
        self.current_step_index = min(final_index, current + 1)
        self.render_current()

    def _playback(self, payload: dict) -> dict:
        """Fencepost indexing: N trace entries -> N+1 displayable states
        (seed, after edit 1, ..., after edit N). step_index==0 is the seed
        (trace[0]'s topology_before); step_index==k>0 is trace[k-1]'s
        topology_after."""
        trace = payload["trace"]
        final_index = len(trace)
        step_index = final_index if self.current_step_index is None else min(self.current_step_index, final_index)

        if step_index == 0:
            topology = trace[0]["topology_before"] if trace else payload["topology"]
            rule, params, targets = "seed_from_grid", payload.get("seed_params", {}), []
        else:
            step = trace[step_index - 1]
            topology = step["topology_after"]
            rule, params, targets = step["rule"], step["params"], step["targets"]

        return {
            "run_name": payload["run_name"],
            "seed_params": payload.get("seed_params", {}),
            "topology": topology,
            "step_index": step_index,
            "step_count": final_index,
            "rule": rule,
            "params": params,
            "targets": targets,
            "validity": _validity(topology),
        }

    def render_current(self):
        rendered = self._playback(self.runs[self.current_index])
        self._clear_scene()
        self._draw(rendered)
        self._set_status(rendered)
        self._set_info_overlay(rendered)
        self._print_summary(rendered)

    def _clear_scene(self):
        for sceneobject in list(self.viewer.scene.objects):
            self.viewer.scene.remove(sceneobject, rebuild_buffers=False)

    def _draw(self, rendered: dict):
        V, F = rendered["topology"]["V"], rendered["topology"]["F"]
        mesh = Mesh.from_vertices_and_faces(V, F)
        targets = set(rendered["targets"]) if rendered["rule"] == "add_strip" else set()
        vertexcolor = {v: TARGET_COLOR for v in targets} if targets else None
        self.viewer.scene.add(
            mesh,
            show_vertices=True,
            vertexcolor=vertexcolor or DEFAULT_VERTEX_COLOR,
            facecolor=DEFAULT_FACE_COLOR,
            edgecolor=Color(0, 0, 0),
        )

    def _set_status(self, rendered: dict):
        if self._statusbar is None:
            return
        message = (
            "run {0}/{1} '{2}' | step {3}/{4} rule={5} | V={6} F={7} valid={8}"
        ).format(
            self.current_index + 1, len(self.runs), rendered["run_name"],
            rendered["step_index"], rendered["step_count"], rendered["rule"],
            len(rendered["topology"]["V"]), len(rendered["topology"]["F"]),
            rendered["validity"]["valid_quad_mesh"],
        )
        self._statusbar.showMessage(message)

    def _set_info_overlay(self, rendered: dict):
        if self._info_overlay is None:
            return
        params_str = ", ".join(f"{k}={v}" for k, v in (rendered["params"] or {}).items()) or "-"
        targets_str = ",".join(str(t) for t in rendered["targets"]) or "-"
        seed_str = ", ".join(f"{k}={v}" for k, v in rendered["seed_params"].items()) or "-"
        validity = rendered["validity"]
        self._info_overlay.setText(
            "Run {0}/{1}: {2}\n"
            "seed params: {3}\n"
            "step {4}/{5}: {6}\n"
            "rule params: {7}\n"
            "targets: {8}\n"
            "V={9} F={10}  valid_quad_mesh={11} orphans={12}".format(
                self.current_index + 1, len(self.runs), rendered["run_name"],
                seed_str,
                rendered["step_index"], rendered["step_count"], rendered["rule"],
                params_str,
                targets_str,
                len(rendered["topology"]["V"]), len(rendered["topology"]["F"]),
                validity["valid_quad_mesh"], validity["orphans"] or "-",
            )
        )
        self._info_overlay.adjustSize()
        self._info_overlay.raise_()
        self._info_overlay.show()

    def _print_summary(self, rendered: dict):
        print(
            "[{0}/{1}] {2}  step {3}/{4}  rule={5}  params={6}  targets={7}  "
            "V={8} F={9}  valid={10} orphans={11}".format(
                self.current_index + 1, len(self.runs), rendered["run_name"],
                rendered["step_index"], rendered["step_count"], rendered["rule"],
                rendered["params"] or "-", rendered["targets"] or "-",
                len(rendered["topology"]["V"]), len(rendered["topology"]["F"]),
                rendered["validity"]["valid_quad_mesh"], rendered["validity"]["orphans"] or "-",
            ),
            flush=True,
        )


def main():
    if Viewer is None:
        print(f"viewer_error: compas_viewer import failed: {VIEWER_IMPORT_ERROR}", file=sys.stderr)
        return 1

    runs = _load_runs(RUNS_DIR)
    viewer = Viewer()
    browser = TopologyRunViewer(viewer, runs)
    browser.init_controls()
    browser.render_current()

    print("Left/Right: switch run (generation) | Up/Down: switch step (rule application)", flush=True)
    viewer.show()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
