"""VRC World Loader の起動用スクリプト。本体は vrcwl パッケージにある。

    python VRCWorldLoader.py
"""

from vrcwl.app import VRChatWorldLoader, main

__all__ = ["VRChatWorldLoader", "main"]

if __name__ == "__main__":
    main()
