from __future__ import annotations

from ..config import Settings
from .base import CostProvider


def build_provider(settings: Settings) -> CostProvider:
    if settings.provider == "aws":
        from .aws import AwsCostExplorerProvider

        return AwsCostExplorerProvider()
    from .sample import SampleCsvProvider

    return SampleCsvProvider(settings.data_dir)
