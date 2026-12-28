"""运行期基础服务：数据位置、可靠写入与 TXT 解码。"""

from .locations import preferred_face, store_root
from .persistence import publish_text
from .textcodec import canonical_breaks, decode_book_bytes

__all__ = ["canonical_breaks", "decode_book_bytes", "preferred_face", "publish_text", "store_root"]
