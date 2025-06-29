
from typing import NamedTuple, Callable, Any, Dict


class TaskSpec(NamedTuple):

    name: str
    should_run: bool
    factory: Callable[..., Any]
    params: Dict[str, Any]
