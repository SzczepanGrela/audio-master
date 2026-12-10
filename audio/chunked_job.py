

from dataclasses import dataclass
from multiprocessing.pool import AsyncResult, Pool

import numpy as np


@dataclass(frozen=True)
class ChunkedJob:

    pool: Pool
    futures: list[AsyncResult]
    separate_channels: bool

    def samples(self) -> list[np.ndarray]:
        chunks = [future.get() for future in self.futures]
        if self.separate_channels:
            return [np.column_stack(chunks).reshape(-1)]
        return chunks
