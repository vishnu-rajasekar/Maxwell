"""Convergence reporting: dump per-iteration history to CSV/JSON and a
convergence plot. This is the artifact you check first when a topology
"fails to converge" later -- did it stall, diverge, or oscillate?"""
from __future__ import annotations
import csv
import json
from pathlib import Path
from typing import List
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .solver import IterationRecord


def write_history_csv(history: List[IterationRecord], path):
    fields = ["iteration", "max_planarity_error", "mean_planarity_error",
              "max_envelope_error", "mean_envelope_error", "max_step",
              "energy", "elapsed_s"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for rec in history:
            w.writerow({k: getattr(rec, k) for k in fields})


def write_summary_json(history: List[IterationRecord], config, converged: bool, path):
    last = history[-1] if history else None
    summary = {
        "converged": converged,
        "n_iterations": len(history),
        "tol_planarity": config.tol_planarity,
        "tol_step": config.tol_step,
        "final": None if last is None else {
            "max_planarity_error": last.max_planarity_error,
            "mean_planarity_error": last.mean_planarity_error,
            "max_envelope_error": last.max_envelope_error,
            "mean_envelope_error": last.mean_envelope_error,
            "max_step": last.max_step,
            "energy": last.energy,
        },
    }
    with open(path, "w") as f:
        json.dump(summary, f, indent=2)
    return summary


def plot_convergence(history: List[IterationRecord], path):
    its = [r.iteration for r in history]
    fig, axes = plt.subplots(2, 1, figsize=(7, 7), sharex=True)

    axes[0].semilogy(its, [max(r.max_planarity_error, 1e-16) for r in history], label="max planarity err")
    axes[0].semilogy(its, [max(r.max_envelope_error, 1e-16) for r in history], label="max envelope err")
    axes[0].semilogy(its, [max(r.max_step, 1e-16) for r in history], label="max vertex step")
    axes[0].set_ylabel("error (log scale)")
    axes[0].legend()
    axes[0].grid(True, which="both", alpha=0.3)

    axes[1].plot(its, [r.energy for r in history], color="darkred", label="total energy")
    axes[1].set_xlabel("iteration")
    axes[1].set_ylabel("energy")
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)

    fig.suptitle("Convergence report")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
