class CycleError(Exception):
    pass


def order(needs):
    """Sort jobs so that each comes after everything it needs.

    needs: {"job": ["other", ...]}. Jobs named only as a need are included.
    """
    done, open_, out = set(), set(), []

    def visit(job):
        if job in done:
            return
        if job in open_:
            raise CycleError(f"{job} needs itself")
        open_.add(job)
        for other in needs.get(job, ()):
            visit(other)
        open_.discard(job)
        done.add(job)
        out.append(job)

    for job in needs:
        visit(job)
    return out
