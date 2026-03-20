from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from typing import Any, Callable, Dict


def run_timed_sync(
    *,
    operation_name: str,
    sync_fn: Callable[..., Dict[str, Any]],
    logger: logging.Logger,
    timeout_seconds: float,
    args: tuple[Any, ...] = (),
    kwargs: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    started = time.perf_counter()
    sync_kwargs = kwargs or {}

    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="knowledge-sync")
    try:
        future = executor.submit(sync_fn, *args, **sync_kwargs)
        try:
            result = future.result(timeout=timeout_seconds)
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.info("%s completed in %.1f ms", operation_name, elapsed_ms)
            executor.shutdown(wait=False, cancel_futures=False)
            return result if isinstance(result, dict) else {}
        except TimeoutError:
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.warning(
                "%s timed out after %.1f ms; continuing without waiting for knowledge sync",
                operation_name,
                elapsed_ms,
            )
            future.cancel()
            executor.shutdown(wait=False, cancel_futures=True)
            return {}
        except Exception:
            logger.exception("%s failed during knowledge sync", operation_name)
            executor.shutdown(wait=False, cancel_futures=True)
            return {}
    except Exception:
        executor.shutdown(wait=False, cancel_futures=True)
        raise
