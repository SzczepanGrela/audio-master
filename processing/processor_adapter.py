
from typing import Any, Type


class ProcessorAdapter:


    def __init__(self, processor_cls: Type, handler: Any) -> None:

        self._processor_cls = processor_cls
        self._handler = handler

    def process(self, samples: Any, **params: Any) -> Any:


        return self._processor_cls.process(self._handler, samples, **params)