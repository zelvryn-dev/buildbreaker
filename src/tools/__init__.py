"""BuildBreaker tools — the only actions the agent can take.

* ``github`` — READ-ONLY fetch: CI log, PR diff (always allowed).
* ``sandbox`` — reproduce the failure in a temp dir (sandboxed).
* ``propose`` — allow-listed writes ONLY: DRAFT PR or one PR comment,
  at most one write per run.

There is no push, merge, delete, force-push, deploy, close/reopen, DM,
email, or spend-money tool in this codebase. If a run ever "needs" one of
those, that is a stop condition, not a missing feature.
"""

from . import github, propose, sandbox

__all__ = ["github", "sandbox", "propose"]
