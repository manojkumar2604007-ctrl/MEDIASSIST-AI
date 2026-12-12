import gc
import logging
from threading import Lock
from typing import Callable

from app.core.config import Settings

logger = logging.getLogger(__name__)


class ModelMemoryManager:
    """Coordinates lazy local ML model slots to stay within bounded CPU RAM."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._unload_hooks: dict[str, Callable[[], None]] = {}
        self._threads_configured = False

    def register(self, slot_name: str, unload_fn: Callable[[], None]) -> None:
        with self._lock:
            self._unload_hooks[slot_name] = unload_fn

    def before_load(self, slot_name: str, settings: Settings) -> None:
        """Configure bounded CPU threads and optionally evict other heavy local models."""
        with self._lock:
            if not self._threads_configured:
                try:
                    import torch

                    torch.set_num_threads(max(1, int(settings.AI_CPU_THREADS)))
                except Exception:  # noqa: BLE001
                    pass
                self._threads_configured = True

            if settings.AI_EXCLUSIVE_LOCAL_MODEL_MEMORY:
                for other_slot, unload_fn in list(self._unload_hooks.items()):
                    if other_slot != slot_name:
                        try:
                            unload_fn()
                            logger.info(
                                "Evicted cached local AI model '%s' before loading '%s' to preserve RAM.",
                                other_slot,
                                slot_name,
                            )
                        except Exception:  # noqa: BLE001
                            pass
                gc.collect()


model_memory_manager = ModelMemoryManager()
