"""Seller tool for Pro license keys. Run on YOUR PC only.

  python tools/make_license.py init            # once: create signing key, write public key into the app
  python tools/make_license.py new 주문번호123  # make a key for one buyer
  python tools/make_license.py check <key>     # verify a key

The private key is saved OUTSIDE the repo (~/.maeshillock_signing_key). Back it up somewhere safe:
if you lose it you can't make keys that the released app accepts. Never commit it.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import maeshillock_core as core  # noqa: E402

KEY_FILE = Path.home() / ".maeshillock_signing_key"
CORE_FILE = Path(__file__).resolve().parent.parent / "maeshillock_core.py"


def load_private() -> bytes:
    if not KEY_FILE.exists():
        sys.exit(f"서명 키가 없습니다. 먼저 init 을 실행하세요. ({KEY_FILE})")
    return bytes.fromhex(KEY_FILE.read_text().strip())


def init():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    if KEY_FILE.exists():
        sys.exit(f"이미 서명 키가 있습니다: {KEY_FILE}\n새로 만들면 기존 라이선스가 모두 무효가 되므로 직접 지운 뒤 다시 실행하세요.")
    priv = Ed25519PrivateKey.generate()
    raw = priv.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                             serialization.NoEncryption())
    pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    KEY_FILE.write_text(raw.hex())
    try:
        KEY_FILE.chmod(0o600)
    except OSError:
        pass
    src = CORE_FILE.read_text(encoding="utf-8")
    src = re.sub(r'LICENSE_PUBLIC_KEY = "[0-9a-f]*"', f'LICENSE_PUBLIC_KEY = "{pub}"', src)
    CORE_FILE.write_text(src, encoding="utf-8")
    print(f"서명 키 저장: {KEY_FILE}  (꼭 백업하세요, 절대 커밋하지 마세요)")
    print(f"공개 키를 maeshillock_core.py 에 넣었습니다: {pub}")
    print("이 변경을 커밋하고 다시 빌드해야 배포판에서 키가 통합니다.")


def new(buyer: str):
    key = core.make_license(buyer, load_private())
    pub = core.LICENSE_PUBLIC_KEY
    if pub and core.license_info(key, pub) != buyer:
        sys.exit("오류: 앱에 들어 있는 공개 키와 서명 키가 맞지 않습니다.")
    print(key)


def check(key: str):
    who = core.license_info(key)
    print(f"유효한 키입니다: {who}" if who else "유효하지 않은 키입니다.")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "init":
        init()
    elif len(sys.argv) >= 3 and sys.argv[1] == "new":
        new(" ".join(sys.argv[2:]))
    elif len(sys.argv) >= 3 and sys.argv[1] == "check":
        check(sys.argv[2])
    else:
        print(__doc__)
