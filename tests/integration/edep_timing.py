"""Run inside the production container to verify source-to-edep vertex timing.

    python3 tests/integration/edep_timing.py

Requires the candidate dlpgen_opt package on PYTHONPATH (or installed).
"""
from __future__ import annotations

import csv
import math
from pathlib import Path
import tempfile

import ROOT

from dlpgen_opt.config import load_config
from dlpgen_opt.layout import JobLayout
from dlpgen_opt.pipeline import Pipeline


def main():
    repository = Path(__file__).resolve().parents[2]
    times = [0.0, 17.25, -2.5]
    config = load_config(repository / "configs/production.smoke.yaml")
    config.production.generator_calls_per_job = len(times)
    with tempfile.TemporaryDirectory(prefix="edep-timing-") as directory:
        config.production.output_dir = Path(directory)
        layout = JobLayout.for_job(config, 0)
        layout.create()
        mass = 0.939565
        energy = mass + 0.3
        rows = [dict(
            call_id=index, interaction_id=0, particle_id=0,
            particle_in_interaction=0, status_code=1, pdg_code=2112,
            parent0=0, parent1=0, child_first=0, child_last=0,
            px=0, py=0, pz=math.sqrt(energy**2 - mass**2),
            energy=energy, mass=mass, x=0, y=0, z=0, t=time,
        ) for index, time in enumerate(times)]
        with layout.source_csv.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        pipeline = Pipeline(config)
        pipeline.source.finalize(config, layout)
        pipeline.edep_sim(0)

        assert ROOT.gSystem.Load("libedepsim_io") >= 0
        source = ROOT.TFile.Open(str(layout.edep_output))
        tree = source.Get("EDepSimEvents")
        assert tree.GetEntries() == len(times)
        observed = []
        for entry in tree:
            event = entry.Event
            assert len(event.Primaries) == 1
            observed.append(float(event.Primaries[0].GetPosition().T()))
        source.Close()
        assert all(abs(actual - expected) < 1e-9
                   for actual, expected in zip(observed, times)), observed
        print(f"PASS: source times preserved in edep-sim output: {observed} ns")


if __name__ == "__main__":
    main()
