from __future__ import annotations

import sys
from pathlib import Path

# Add current generated directory to sys.path so processing_pb2_grpc can import processing_pb2
_generated_dir = str(Path(__file__).parent.resolve())
if _generated_dir not in sys.path:
    sys.path.insert(0, _generated_dir)

from . import processing_pb2
from . import processing_pb2_grpc

__all__ = ["processing_pb2", "processing_pb2_grpc"]
