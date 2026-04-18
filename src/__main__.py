# -*- coding: utf-8 -*-
"""
包入口：支持 python -m src.cli check 和 python -m src.web
"""
import sys


def main():
    """根据 __name__ 判断调用 CLI 还是 Web"""
    if __name__ == "__main__":
        # 直接运行时，默认为 CLI
        from .cli import main as cli_main
        cli_main()
    else:
        # 作为模块运行时，根据模块名判断
        # python -m src 时 module_name 为 __main__
        from .cli import main as cli_main
        cli_main()


if __name__ == "__main__":
    main()
