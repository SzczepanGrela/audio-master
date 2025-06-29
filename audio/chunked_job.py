

from dataclasses import dataclass
from multiprocessing.pool import AsyncResult, Pool
from queue import Queue


@dataclass(frozen=True)
class ChunkedJob:

    pool: Pool
    future: AsyncResult
    queue: Queue
    total: int