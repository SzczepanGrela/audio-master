
import time
import logging
import functools
from typing import Callable, TypeVar, Any, cast

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


def timing_decorator(func: F) -> F:

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start_time = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - start_time
            logger.info(f"⏱️ '{func.__name__}' executed in {elapsed:.4f} seconds.")

    return cast(F, wrapper)
