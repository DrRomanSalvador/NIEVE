def _record_timing(name, value):
    timings = _REQUEST_TIMINGS.get()
    if timings is not None:
        with _TIMING_LOCK:
            timings[name] = timings.get(name, 0.0) + float(value)
