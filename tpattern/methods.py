"""
Machine-generated Methods statement — the settings *and their semantics*.
=========================================================================

The single most transparent thing an open implementation can do is state, in full,
not only *which* settings were used but *what each one does*. Reporting a value
("frequent-event exclusion = 1.50") does not make a result reproducible if the
value's behaviour is hidden — two tools can read the same number and act
differently (see the note's Section 3.1). So `methods_text()` emits a complete,
paste-ready Methods paragraph in which every parameter is accompanied by its
operational definition, generated from the actual `Config` that was run.

    from tpattern import methods_text
    print(methods_text(config, observations=obs, calibration=result))
"""

from __future__ import annotations

from . import __version__ as VERSION   # the package version string (kept in step with pyproject)
CONCEPT_DOI = "10.5281/zenodo.21397543"


def methods_text(config, *, observations=None, calibration=None,
                 cite: bool = True) -> str:
    """Return a Methods-section description of a tpattern analysis.

    Every setting is stated with its operational definition, so the parameter
    *semantics* travel with the analysis, not merely their values. Pass the
    `observations` to include the sample size and total observation time, and a
    `CalibrationResult` to describe the surrogate null and error control.
    """
    s = []

    # --- provenance ---
    if cite:
        s.append(
            f"T-pattern detection was performed with tpattern (v{VERSION}; "
            f"Callaway, 2026; https://doi.org/{CONCEPT_DOI}), an open-source "
            f"implementation of Magnusson's (2000) T-pattern algorithm.")
    else:
        s.append("T-pattern detection was performed with tpattern, an open-source "
                 "implementation of Magnusson's (2000) T-pattern algorithm.")

    # --- data ---
    if observations is not None:
        n_obs = len(observations)
        n_ev = sum(len(o.events) for o in observations)
        T = sum(max(o.end - o.start, 1) for o in observations)
        s.append(f"The sample comprised {n_obs} observations containing {n_ev} "
                 f"event occurrences over {T} time units of total observation window.")
        # Report the effective sample: how many observations can actually host a
        # pattern (two or more events). The rest still set the baseline rates, so
        # they are not discarded, but reporting only the submitted count would
        # overstate what was analysed.
        n_host = sum(1 for o in observations if len(o.events) >= 2)
        if n_host < n_obs:
            s.append(f"Of these, {n_host} observations contained at least two events and "
                     f"could therefore contain a pattern; the remaining {n_obs - n_host} "
                     f"contributed to the baseline event rates but could not themselves "
                     f"host a detected pattern.")

    # --- core detection ---
    s.append(
        f"For each ordered pair (A, B) of a detected pattern and an event type, the "
        f"critical interval was the time window, among those in which B followed A more "
        f"often than expected under the NX/T baseline, that captured the most A-to-B "
        f"matches (ties broken toward the smaller p-value, then the narrower window); the "
        f"baseline is the probability of at least one B in a window of that width given "
        f"B's overall rate pooled over the sample, and significance was the upper-tail "
        f"binomial probability of the observed number of matches, thresholded at "
        f"α = {config.alpha}. Occurrences were matched one to one by greedy interval "
        f"scheduling, and each event occurrence could fill at most one role within one "
        f"occurrence of a pattern (distinct-token rule). Patterns were built bottom-up "
        f"into a binary hierarchy by extending a detected pattern with one event type at "
        f"either end (two multi-event patterns were not joined), and were required to "
        f"recur at least {config.min_occurrence} times.")

    # --- frequent-event exclusion (the setting whose semantics matter most) ---
    if getattr(config, "exclude_events", None) is not None:
        ex = config.exclude_events
        if ex:
            s.append(f"The following event types were excluded from pattern "
                     f"construction (retained for baseline counts only): "
                     f"{', '.join(ex)}.")
        else:
            s.append("No event types were excluded from pattern construction.")
    elif getattr(config, "freq_exclude", None) is not None:
        if getattr(config, "freq_exclude_mode", "per_observation") == "theme_sd":
            rule = (f"Event types whose total number of occurrences exceeded the mean "
                    f"plus {config.freq_exclude} standard deviations of the event-type "
                    f"frequency distribution (THEME's frequent-event rule, "
                    f"freq_exclude_mode = 'theme_sd') were excluded from building "
                    f"patterns; they were retained in the univariate baseline counts. "
                    f"Note that this threshold is defined on the distribution of total "
                    f"frequencies across types, not on occurrences per observation.")
        else:
            rule = (f"Event types whose mean number of occurrences per observation exceeded "
                    f"{config.freq_exclude} were excluded from building patterns (the "
                    f"frequent-event exclusion); they were retained in the univariate "
                    f"baseline counts. Note that this threshold is defined on mean "
                    f"occurrences per observation.")
        s.append(rule)
        excluded = _excluded_types(config, observations)
        if excluded is not None:
            s.append(f"Under this rule the excluded type(s) were: {', '.join(excluded)}."
                     if excluded else "Under this rule no event type was excluded.")
    else:
        s.append("No frequent-event exclusion was applied; all event types were "
                 "eligible to build patterns.")

    # --- concurrency handling ---
    if getattr(config, "collapse_duplicates", True):
        s.append(
            "Multiple records of one event type at an identical timestamp were "
            "collapsed to a single occurrence, since they occupy one point in the "
            "process and retaining them would inflate that type's baseline rate.")
    if getattr(config, "min_lag", 0) and config.min_lag >= 1:
        s.append(
            f"A genuine temporal gap of at least {config.min_lag} time unit(s) was "
            f"required between two linked events (min_lag = {config.min_lag}); events "
            f"sharing a timestamp were therefore treated as co-occurrence and excluded "
            f"from directional pattern detection.")
    else:
        s.append(
            "Events sharing a timestamp were permitted to form directional links "
            "(min_lag = 0); where timestamps are coarsely resolved this treats "
            "co-timed events as ordered, and such links should be read as "
            "co-occurrence rather than sequence.")

    # --- reduction / pruning options ---
    if getattr(config, "completeness", True):
        s.append("Patterns whose every occurrence was contained within a longer "
                 "detected pattern were removed (completeness competition).")
    else:
        s.append("Completeness competition was disabled, so patterns fully contained "
                 "within longer ones were retained and counted separately.")
    # These change the reported counts and the size of the multiple-comparison family,
    # so they belong in the Methods whether or not they are left at their defaults.
    if getattr(config, "collapse_equivalent", True):
        s.append("Patterns sharing an identical set of occurrences (the two directions "
                 "of a co-timed pair, or different bracketings of one chain) were "
                 "collapsed to a single representative before counting and before "
                 "correction, so perfectly dependent duplicates were neither reported "
                 "nor tested twice.")
    else:
        s.append("Occurrence-equivalent patterns were not collapsed, so different "
                 "bracketings of the same chain appear as separate patterns and enter "
                 "the multiple-comparison family separately.")
    if getattr(config, "include_univariate", True):
        s.append("Univariate (single-event-type) patterns were retained in the output "
                 "as the Level-0 baseline rows.")
    else:
        s.append("Univariate (single-event) patterns were excluded from the output.")
    # Zero and None both mean "off" for these, as they do in the engine.
    if getattr(config, "lumping_factor", None):
        s.append(f"A lumping factor of {config.lumping_factor} was applied: when a "
                 f"pair (A, B) formed with a forward conditional probability above this "
                 f"value, the dependent terminal was removed from the remaining search.")
    else:
        s.append("No lumping factor was applied.")
    if getattr(config, "max_edges", None):
        s.append(f"The critical-interval search was capped at {config.max_edges} "
                 f"candidate window boundaries per pair, so the window search was "
                 f"approximate rather than exhaustive.")
    else:
        s.append("The critical-interval search was exhaustive over candidate windows.")
    if getattr(config, "max_level", 8) != 8:
        s.append(f"The pattern hierarchy was capped at {config.max_level} levels.")
    if getattr(config, "min_samples_frac", None):
        s.append(f"Patterns were additionally required to occur in at least "
                 f"{config.min_samples_frac:.0%} of observations (bout support).")
    else:
        s.append("No minimum bout-support threshold was applied; the fraction of "
                 "observations each pattern occurs in is reported rather than "
                 "filtered on.")

    # --- calibration / significance ---
    if calibration is not None:
        null_name = {"profile": "profile-preserving", "rotation": "rotation",
                     "shuffle": "shuffling"}.get(calibration.null, calibration.null)
        s.append(
            f"Every detected pattern was then tested against a {null_name} surrogate "
            f"null: {calibration.B} surrogate datasets were generated and run through "
            f"the identical detection pipeline, giving a Monte-Carlo empirical p-value "
            f"per pattern (so the test is automatically corrected for the selection "
            f"over candidate intervals)"
            + ("; a surrogate counted against a pattern when its own best pattern of "
               "the same signature reached at least the observed pattern's analytic "
               "strength (-log10 of its critical-interval p-value)"
               if getattr(calibration, "statistic", "count") == "strength" else "")
            + f". Because the empirical p-value cannot fall "
            f"below 1/({calibration.B}+1), family-wise claims require the surrogate "
            f"count to be raised accordingly. Multiplicity was controlled by the "
            f"Benjamini-Hochberg false-discovery rate (q ≤ {calibration.q_target}); "
            f"because patterns that share event occurrences are tested on "
            f"overlapping evidence and so yield dependent p-values, the "
            f"Benjamini-Yekutieli q-value, which controls the false-discovery rate "
            f"under arbitrary dependence, is reported alongside it, and for "
            f"confirmatory claims the Holm family-wise error rate "
            f"(α = {calibration.alpha}) was applied. Each correction was stratified "
            f"by pattern level, so q-values are comparable within a level but not "
            f"across levels, whose correction families differ in size.")
        seed = getattr(calibration, "seed", None)
        if seed is not None:
            s.append(f"The surrogates were drawn with random seed {seed} "
                     f"(Python {_py_version()}, NumPy {_np_version()}), which fixes the "
                     f"surrogate stream for an identical input file.")

    if cite:
        s.append(
            f"The analysis is fully reproducible from the archived software "
            f"(https://doi.org/{CONCEPT_DOI}); the settings above, including each "
            f"parameter's operational definition, are emitted by the software itself.")

    return " ".join(s)


def _py_version() -> str:
    import platform
    return platform.python_version()


def _np_version() -> str:
    try:
        import numpy
        return numpy.__version__
    except Exception:          # pragma: no cover
        return "unknown"


def _excluded_types(config, observations):
    """The event types the frequency rule sets aside, computed exactly as the engine
    does (on collapsed points); None when the data were not given."""
    if observations is None:
        return None
    counts: dict[str, int] = {}
    for o in observations:
        seen: set = set()
        for t, ev in o.events:
            if getattr(config, "collapse_duplicates", True):
                if (ev, t) in seen:
                    continue
                seen.add((ev, t))
            counts[ev] = counts.get(ev, 0) + 1
    return sorted(config.excluded_types(counts, len(observations)))
