"""Agent Checkpointing - Save and restore agent state."""

import json
import logging
from typing import Optional, Dict, Any, List
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class Checkpoint:
    """A checkpoint of agent state."""

    id: str
    agent_id: str
    timestamp: str
    state: Dict[str, Any]
    metadata: Dict[str, Any]


@dataclass
class CheckpointConfig:
    """Configuration for checkpointing."""

    enabled: bool = True
    storage_path: Path = None


class CheckpointManager:
    """Save and restore agent state."""

    def __init__(
        self, config: CheckpointConfig = None, storage_path: Path = None, compress: bool = False
    ):
        self.config = config or CheckpointConfig()

        if storage_path is not None:
            self.config.storage_path = storage_path

        if self.config.storage_path is None:
            self.config.storage_path = Path.home() / ".nexus" / "checkpoints"

        self.config.storage_path.mkdir(parents=True, exist_ok=True)
        self.compress = compress

    async def save(
        self,
        agent_id: str,
        state: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Save agent state to checkpoint."""
        checkpoint_id = f"{agent_id}_{int(datetime.now().timestamp())}"

        checkpoint = Checkpoint(
            id=checkpoint_id,
            agent_id=agent_id,
            timestamp=datetime.now().isoformat(),
            state=state,
            metadata=metadata or {},
        )

        checkpoint_path = self.config.storage_path / f"{checkpoint_id}.json"

        with open(checkpoint_path, "w") as f:
            json.dump(asdict(checkpoint), f, default=str)

        await self._cleanup_old_checkpoints(agent_id)

        logger.info(f"Saved checkpoint: {checkpoint_id}")
        return checkpoint_id

    async def restore(
        self,
        agent_id: str,
        checkpoint_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Restore agent state from checkpoint."""
        if checkpoint_id is None:
            checkpoint_id = await self._get_latest_checkpoint(agent_id)

        if not checkpoint_id:
            return None

        checkpoint_path = self.config.storage_path / f"{checkpoint_id}.json"

        if not checkpoint_path.exists():
            return None

        try:
            with open(checkpoint_path, "r") as f:
                checkpoint_data = json.load(f)

            checkpoint = Checkpoint(**checkpoint_data)
            logger.info(f"Restored checkpoint: {checkpoint_id}")
            return checkpoint.state

        except Exception as e:
            logger.error(f"Failed to restore checkpoint: {e}")
            return None

    async def _get_latest_checkpoint(self, agent_id: str) -> Optional[str]:
        """Get the latest checkpoint ID for an agent."""
        checkpoints = sorted(
            self.config.storage_path.glob(f"{agent_id}_*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        return checkpoints[0].stem if checkpoints else None

    async def _cleanup_old_checkpoints(self, agent_id: str, max_keep: int = 5) -> None:
        """Clean up old checkpoints."""
        checkpoints = sorted(
            self.config.storage_path.glob(f"{agent_id}_*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )

        for old in checkpoints[max_keep:]:
            old.unlink()
