import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from monitor import classify, confirm
from network import connect_with_retry

assert classify(72, 40, 65) == "wet"
assert classify(30, 40, 65) == "dry"
assert classify(62, 40, 65, "wet") == "wet"
assert classify(62, 40, 65, "safe") == "safe"
assert classify(None, 40, 65) == "error"
assert confirm([{"h": 70}] * 2, 40, 65, "safe") == "safe"
assert confirm([{"h": 70}] * 3, 40, 65, "safe") == "wet"


class Fail:
    def connect(self, *args, **kwargs):
        raise OSError("refused")


assert connect_with_retry(Fail(), "x", sleep=lambda s: None) is False
print("全部通過")
