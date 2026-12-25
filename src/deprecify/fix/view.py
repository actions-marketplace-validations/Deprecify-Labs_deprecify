"""A fix as the page shows it."""

from __future__ import annotations

from dataclasses import asdict

from deprecify.fix import words
from deprecify.fix.diff import rows
from deprecify.fix.job import Job
from deprecify.yourcode.keys import mask


def view(job: Job) -> dict:
    made, at = job.made, job.at
    return {
        "problems": [p.id for p in job.problems],
        "picked": job.picked,
        "state": job.state,
        "step": job.step,
        "error": job.error,
        "title": words.title(job.solved(), job.picked),
        "files": [rows(change) for change in made.report.changes] if made else [],
        "notes": words.notes(made.report.notes) if made else [],
        "hand": made.hand if made else [],
        "said": made.locked_out if made else {},
        "left": job.left,
        "tests": asdict(job.tested),
        "git": bool(at and at.commit),
        "commit": at.commit if at else "",
        "unsaved": len(at.unsaved) if at else 0,
        "saved": job.saved,
        "stopped": job.stopped.is_set(),
        "description": mask(words.description(job.solved(), made, job.tested)) if made else "",
    }
