
import logging
from typing import Any, Tuple, Optional, Dict, Protocol
from multiprocessing import Queue

from pydub import AudioSegment

logger = logging.getLogger(__name__)


class AudioProcessor(Protocol):

    def process(self, chunk: AudioSegment, **kwargs: Any) -> AudioSegment:
        ...


def process_chunk_worker(
    args: Tuple[AudioSegment, AudioProcessor, Dict[str, Any], int, Optional[Queue]]
) -> AudioSegment:

    # Unpack arguments
    chunk, processor, kwargs, chunk_id, progress_queue = args

    logger.debug(
        "Worker started for chunk %d with params: %s", chunk_id, kwargs
    )

    try:
        # Clean up parameters that processors may not expect
        processing_params = {k: v for k, v in kwargs.items() if k != 'new_channels'}

        # Process the chunk
        processed_chunk = processor.process(chunk, **processing_params)
        logger.debug("Chunk %d processed successfully.", chunk_id)

        # Report progress
        if progress_queue:
            progress_queue.put({'chunk_id': chunk_id, 'status': 'completed'})
            logger.debug("Progress for chunk %d sent to queue.", chunk_id)

        return processed_chunk

    except Exception as exc:
        logger.error(
            "Error processing chunk %d: %s", chunk_id, exc, exc_info=True
        )
        if progress_queue:
            progress_queue.put({
                'chunk_id': chunk_id,
                'status': 'error',
                'error': str(exc)
            })
        raise


def process_with_handler(
    processor_cls: Any,
    handler: Any,
    chunk: AudioSegment,
    **params: Any
) -> AudioSegment:

    return processor_cls.process(handler, chunk, **params)
