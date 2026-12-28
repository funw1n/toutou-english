"""把一个完整文本原子地发布到目标文件。"""
from __future__ import annotations

import os
import time
import uuid
from pathlib import Path


def publish_text(destination: Path, payload: str) -> None:
    """先写同目录暂存文件再替换目标。

    Windows 上索引器或安全软件可能短时间占用目标，因此替换与暂存阶段都做有限重试；
    最终仍不可写时抛出原始 ``OSError``，由界面层给出一次性的可读提示。
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    wire = payload.encode("utf-8")
    last_fault: OSError | None = None
    for cycle in range(5):
        staging = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.staging")
        planted = False
        try:
            with staging.open("wb") as sink:
                sink.write(wire)
                sink.flush()
                os.fsync(sink.fileno())
            planted = True
            for pause_round in range(5):
                try:
                    os.replace(staging, destination)
                    return
                except PermissionError as exc:
                    last_fault = exc
                    time.sleep(0.04 * (pause_round + 1))
        except PermissionError as exc:
            last_fault = exc
        except OSError as exc:
            last_fault = exc
            break
        finally:
            try:
                if staging.exists():
                    staging.unlink()
            except OSError:
                pass
        if cycle < 4:
            time.sleep(0.05 * (cycle + 1))
    try:
        with destination.open("wb") as sink:
            sink.write(wire)
            sink.flush()
            os.fsync(sink.fileno())
        return
    except OSError:
        if last_fault is not None:
            raise last_fault
        raise
