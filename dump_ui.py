#!/usr/bin/env python3
import argparse

import uiautomator2 as u2


def main() -> None:
    parser = argparse.ArgumentParser(description="Dump Android UI hierarchy via uiautomator2.")
    parser.add_argument("-d", "--device", required=True, help="Android device identifier")
    parser.add_argument("-o", "--output", required=True, help="Output XML file path")
    args = parser.parse_args()

    d = u2.connect(args.device)
    _ = d.info
    xml = d.dump_hierarchy()

    with open(args.output, "w", encoding="utf-8") as output:
        output.write(xml)


if __name__ == "__main__":
    main()
